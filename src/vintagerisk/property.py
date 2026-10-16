"""The shared metro-level property schema every track reads from.

One row is one metro-month. Tracks 2-7 never touch a raw upstream file; they take
a :func:`validate` d frame in this shape, which means a fix to ingestion
propagates everywhere at once and a schema violation is caught at the boundary
rather than three modules downstream.

Two schema fields are declared but **not populated** from the sources currently
reachable: ``price_per_sqft`` and ``inventory``. Zillow publishes both, but only
in files this build could not reach through an available mirror. They are kept in
the schema (as all-null float columns) so that a later ingestion can fill them
without a migration, and :func:`coverage` reports them as empty rather than
letting a downstream track quietly treat missing data as zero.
"""

from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

#: Identity of the metro-month row.
KEY_COLUMNS = ["region_id", "date"]

#: Descriptive columns carried alongside the key.
LABEL_COLUMNS = ["metro", "state", "size_rank"]

#: Measured value columns. ``None`` is meaningful (metro not covered that month).
VALUE_COLUMNS = [
    "median_price",  # ZHVI, USD, smoothed + seasonally adjusted, 33rd-67th pct tier
    "median_rent",  # ZORI, USD/month, smoothed, SFR + condo + multifamily
    "price_per_sqft",  # not populated by the current ingestion (see module docstring)
    "inventory",  # not populated by the current ingestion (see module docstring)
]

#: Columns that exist but that no reachable source fills in this build.
UNPOPULATED_COLUMNS = ["price_per_sqft", "inventory"]

ALL_COLUMNS = KEY_COLUMNS + LABEL_COLUMNS + VALUE_COLUMNS

DTYPES = {
    "region_id": "int64",
    "metro": "object",
    "state": "object",
    "size_rank": "int64",
    "median_price": "float64",
    "median_rent": "float64",
    "price_per_sqft": "float64",
    "inventory": "float64",
}

#: Sanity bounds. Deliberately wide: these catch unit errors and parse failures
#: (a rent of 4.2 means someone read a thousands-separated field wrong), not
#: unusual markets.
BOUNDS = {
    "median_price": (10_000.0, 5_000_000.0),
    "median_rent": (150.0, 25_000.0),
    "price_per_sqft": (10.0, 5_000.0),
    "inventory": (0.0, 1_000_000.0),
}


class SchemaError(ValueError):
    """Raised when a frame does not satisfy the property schema."""


@dataclass(frozen=True)
class Coverage:
    """What a panel actually contains, per column."""

    n_rows: int
    n_metros: int
    start: pd.Timestamp
    end: pd.Timestamp
    non_null: dict[str, int]

    def fraction(self, column: str) -> float:
        return self.non_null[column] / self.n_rows if self.n_rows else 0.0

    def describe(self) -> str:
        lines = [
            f"{self.n_rows:,} metro-months across {self.n_metros:,} metros, "
            f"{self.start:%Y-%m} to {self.end:%Y-%m}"
        ]
        for col in VALUE_COLUMNS:
            n = self.non_null[col]
            note = "  (not populated by this ingestion)" if n == 0 else ""
            lines.append(f"  {col:<15} {n:>9,} non-null  {self.fraction(col):6.1%}{note}")
        return "\n".join(lines)


def empty() -> pd.DataFrame:
    """An empty frame with the exact schema columns and dtypes."""
    frame = pd.DataFrame({c: pd.Series(dtype=DTYPES.get(c, "float64")) for c in ALL_COLUMNS})
    frame["date"] = pd.Series(dtype="datetime64[ns]")
    return frame[ALL_COLUMNS]


def validate(frame: pd.DataFrame, *, allow_empty_values: bool = True) -> pd.DataFrame:
    """Check ``frame`` against the schema and return it with canonical column order.

    Raises :class:`SchemaError` on: missing columns, wrong date dtype, duplicate
    (region_id, date) keys, non-month-end dates, or values outside :data:`BOUNDS`.
    """
    missing = [c for c in ALL_COLUMNS if c not in frame.columns]
    if missing:
        raise SchemaError(f"missing required columns: {missing}")

    frame = frame[ALL_COLUMNS].copy()

    if not pd.api.types.is_datetime64_any_dtype(frame["date"]):
        raise SchemaError("`date` must be datetime64, got " + str(frame["date"].dtype))

    dup = frame.duplicated(subset=KEY_COLUMNS).sum()
    if dup:
        raise SchemaError(f"{dup} duplicate (region_id, date) rows")

    if len(frame):
        month_end = frame["date"] == (
            frame["date"] + pd.offsets.MonthEnd(0)
        )
        if not month_end.all():
            bad = frame.loc[~month_end, "date"].head(3).tolist()
            raise SchemaError(f"dates must be month-end; e.g. {bad}")

    for col, (lo, hi) in BOUNDS.items():
        series = frame[col].dropna()
        if series.empty:
            if allow_empty_values:
                continue
            raise SchemaError(f"{col} is entirely null")
        out_of_range = series[(series < lo) | (series > hi)]
        if len(out_of_range):
            raise SchemaError(
                f"{col}: {len(out_of_range)} values outside [{lo:,.0f}, {hi:,.0f}], "
                f"e.g. {out_of_range.head(3).tolist()}"
            )

    if (frame["median_price"].isna() & frame["median_rent"].isna()).any():
        n = int((frame["median_price"].isna() & frame["median_rent"].isna()).sum())
        raise SchemaError(f"{n} rows carry neither a price nor a rent; drop them at ingest")

    return frame.sort_values(KEY_COLUMNS).reset_index(drop=True)


def coverage(frame: pd.DataFrame) -> Coverage:
    """Summarise what a validated panel actually covers."""
    return Coverage(
        n_rows=len(frame),
        n_metros=int(frame["region_id"].nunique()),
        start=frame["date"].min(),
        end=frame["date"].max(),
        non_null={c: int(frame[c].notna().sum()) for c in VALUE_COLUMNS},
    )


def price_to_rent(frame: pd.DataFrame) -> pd.Series:
    """Annual price-to-rent multiple (price / (12 x monthly rent)).

    This is the quantity behind the "buy under 15-20x annual rent" folk rule that
    tracks 2 and 3 test. Returns NaN wherever either leg is missing.
    """
    return frame["median_price"] / (12.0 * frame["median_rent"])
