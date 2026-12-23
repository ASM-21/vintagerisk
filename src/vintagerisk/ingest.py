"""Track 1: parse every pinned upstream file into tidy frames.

Everything here is deterministic given the pinned sha256s, so any number
downstream can be traced to (source key, parse function, commit).

Frequency convention: all monthly series are stamped at **month end**, matching
Zillow's own column labels. Annual series (permits, population) keep an integer
``year``. Nothing is forward-filled at ingest; gaps stay as NaN so a track has to
decide explicitly what to do with them.
"""

from __future__ import annotations

import functools
import re

import numpy as np
import pandas as pd

from . import property as prop
from .fetch import fetch
from .sources import (
    ACS1_YEARS,
    CASE_SHILLER_METROS,
    FMR_YEARS,
    JST_MIN_YEAR,
    PERMIT_YEARS,
    QCEW_YEARS,
)

_ID_COLUMNS = ["RegionID", "SizeRank", "RegionName", "RegionType", "StateName"]


def _month_columns(frame: pd.DataFrame) -> list[str]:
    return [c for c in frame.columns if re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(c))]


def zillow_long(key: str, value_name: str, *, region_type: str = "msa") -> pd.DataFrame:
    """Melt a wide Zillow research file into region_id / date / value rows.

    Zillow ships one column per month, which makes every downstream join a
    reshape. This is the only place that reshape happens.
    """
    wide = pd.read_csv(fetch(key))
    months = _month_columns(wide)
    if not months:
        raise ValueError(f"{key}: no YYYY-MM-DD month columns found")
    wide = wide[wide["RegionType"] == region_type]

    long = wide.melt(
        id_vars=[c for c in _ID_COLUMNS if c in wide.columns],
        value_vars=months,
        var_name="date",
        value_name=value_name,
    )
    long["date"] = pd.to_datetime(long["date"])
    long = long.rename(
        columns={
            "RegionID": "region_id",
            "SizeRank": "size_rank",
            "RegionName": "metro",
            "StateName": "state",
        }
    )
    long = long.dropna(subset=[value_name])
    long["region_id"] = long["region_id"].astype("int64")
    long["size_rank"] = long["size_rank"].astype("int64")
    return long[["region_id", "date", "metro", "state", "size_rank", value_name]]


@functools.lru_cache(maxsize=1)
def metro_panel() -> pd.DataFrame:
    """The shared panel: ZHVI price and ZORI rent per metro-month.

    Outer-joined on (region_id, date) so the price-only years 2000-2014 survive
    rather than being truncated to the rent window. Validated against
    :mod:`vintagerisk.property` before it is returned.
    """
    price = zillow_long("zhvi_metro", "median_price")
    rent = zillow_long("zori_metro", "median_rent")

    panel = price.merge(
        rent[["region_id", "date", "median_rent"]],
        on=["region_id", "date"],
        how="outer",
    )

    labels = (
        pd.concat([price, rent])[["region_id", "metro", "state", "size_rank"]]
        .drop_duplicates("region_id")
        .set_index("region_id")
    )
    for col in ["metro", "state", "size_rank"]:
        panel[col] = panel[col].fillna(panel["region_id"].map(labels[col]))
    panel["size_rank"] = panel["size_rank"].astype("int64")

    for col in prop.UNPOPULATED_COLUMNS:
        panel[col] = np.nan

    return prop.validate(panel)


@functools.lru_cache(maxsize=1)
def national_zhvi() -> pd.DataFrame:
    """The Zillow United States aggregate row, used only for validation."""
    return zillow_long("zhvi_metro", "median_price", region_type="country")


@functools.lru_cache(maxsize=1)
def mortgage_rates() -> pd.DataFrame:
    """Monthly 30-year fixed mortgage rate (Freddie Mac PMMS via FRED).

    Coverage is 2003-01 to 2023-07, which is *shorter* than the ZHVI window on
    both ends. Tracks that need a rate clip themselves to this window rather than
    extrapolating; see FINDINGS.md for what that costs.
    """
    raw = pd.read_csv(fetch("mortgage30us"))
    out = pd.DataFrame(
        {
            "date": pd.to_datetime(raw["DATE"]) + pd.offsets.MonthEnd(0),
            "mortgage_rate": raw["MORTGAGE30US"].astype(float) / 100.0,
        }
    )
    return out.sort_values("date").reset_index(drop=True)


@functools.lru_cache(maxsize=1)
def cpi() -> pd.DataFrame:
    """Monthly CPI-U index level, used to deflate prices and rents."""
    raw = pd.read_csv(fetch("cpi_us"))
    out = pd.DataFrame(
        {
            "date": pd.to_datetime(raw["Date"]) + pd.offsets.MonthEnd(0),
            "cpi": raw["Index"].astype(float),
        }
    )
    return out.dropna().sort_values("date").reset_index(drop=True)


def _par_bond_return(y_prev: pd.Series, y_now: pd.Series, maturity: float = 10.0) -> pd.Series:
    """One-month total return on a constant-maturity par bond.

    Buy a par bond yielding ``y_prev``, hold one month, reprice the remaining
    ``maturity - 1/12`` years of cash flows at ``y_now``. Annual compounding,
    coupon accrued monthly. This is the standard reconstruction; it is an
    approximation to an actual 10-year Treasury total return index, and track 6
    treats the bond leg as a benchmark component rather than a headline number.
    """
    n = maturity - 1.0 / 12.0
    disc = (1.0 + y_now) ** (-n)
    price = np.where(
        y_now.abs() < 1e-9,
        1.0 + y_prev * n,
        y_prev * (1.0 - disc) / y_now.replace(0.0, np.nan) + disc,
    )
    return pd.Series(price, index=y_prev.index) + y_prev / 12.0 - 1.0


@functools.lru_cache(maxsize=1)
def market_returns() -> pd.DataFrame:
    """Monthly nominal US equity and 10-year bond total returns (Shiller).

    Equity return includes dividends (monthly 1/12 of the trailing annual rate,
    Shiller's own convention). Used only to build the 60/40 benchmark in track 6.
    """
    raw = pd.read_csv(fetch("shiller"))
    raw["date"] = pd.to_datetime(raw["Date"]) + pd.offsets.MonthEnd(0)
    raw = raw.sort_values("date").reset_index(drop=True)

    price = raw["SP500"].astype(float)
    div = raw["Dividend"].astype(float)
    equity = (price + div.shift(1) / 12.0) / price.shift(1) - 1.0

    yld = raw["Long Interest Rate"].astype(float) / 100.0
    bond = _par_bond_return(yld.shift(1), yld)

    out = pd.DataFrame(
        {
            "date": raw["date"],
            "equity_return": equity,
            "bond_return": bond,
            "cpi": raw["Consumer Price Index"].astype(float),
        }
    )
    return out.dropna(subset=["equity_return"]).reset_index(drop=True)


@functools.lru_cache(maxsize=1)
def case_shiller() -> pd.DataFrame:
    """The 15 Case-Shiller tiered-city indices, long format.

    Genuinely independent of Zillow: repeat-sales methodology on recorded deeds
    rather than a hedonic model over listings and assessments. Track 7 leans on
    that independence.
    """
    frames = []
    for key, metro in CASE_SHILLER_METROS.items():
        raw = pd.read_csv(fetch(key))
        col = [c for c in raw.columns if c != "DATE"][0]
        frames.append(
            pd.DataFrame(
                {
                    "date": pd.to_datetime(raw["DATE"]) + pd.offsets.MonthEnd(0),
                    "metro": metro,
                    "cs_index": raw[col].astype(float),
                }
            )
        )
    return pd.concat(frames, ignore_index=True).dropna().sort_values(["metro", "date"])


_PERMIT_TXT = re.compile(
    r"^\s*(\d{3})\s+(\d{5})\s+(.+?)\s{2,}"
    r"(\d[\d,]*)\s+(\d[\d,]*)\s+(\d[\d,]*)\s+(\d[\d,]*)\s+(\d[\d,]*)\s+(\d[\d,]*)\s*$"
)
_PERMIT_COLS = ["total", "units_1", "units_2", "units_3_4", "units_5plus", "structures_5plus"]


def _permits_txt(path) -> pd.DataFrame:
    rows = []
    with open(path, encoding="latin-1") as fh:
        for line in fh:
            m = _PERMIT_TXT.match(line.rstrip("\n"))
            if not m:
                continue
            vals = [int(v.replace(",", "")) for v in m.groups()[3:]]
            fields = [int(m.group(2)), m.group(3).strip(), *vals]
            rows.append(dict(zip(["cbsa", "name", *_PERMIT_COLS], fields, strict=True)))
    return pd.DataFrame(rows)


def _permits_xls(path) -> pd.DataFrame:
    raw = pd.read_excel(path, header=5)
    raw.columns = [str(c).strip() for c in raw.columns]
    raw = raw.dropna(subset=["CBSA"])
    out = pd.DataFrame(
        {
            "cbsa": raw["CBSA"].astype(int),
            "name": raw["Name"].astype(str).str.strip(),
            "total": pd.to_numeric(raw["Total"], errors="coerce"),
            "units_1": pd.to_numeric(raw["1 Unit"], errors="coerce"),
            "units_2": pd.to_numeric(raw["2 Units"], errors="coerce"),
            "units_3_4": pd.to_numeric(raw["3 and 4 Units"], errors="coerce"),
            "units_5plus": pd.to_numeric(raw["5 Units or More"], errors="coerce"),
        }
    )
    out["structures_5plus"] = np.nan
    return out.dropna(subset=["total"])


@functools.lru_cache(maxsize=1)
def permits() -> pd.DataFrame:
    """Annual metro building permits, Census Building Permits Survey 2013-2024.

    Units authorized, by structure size, keyed on CBSA code. Two file formats
    upstream (fixed-width text through 2018, .xls after), parsed separately and
    stacked.
    """
    frames = []
    for year in PERMIT_YEARS:
        path = fetch(f"permits_{year}")
        frame = _permits_txt(path) if str(path).endswith(".txt") else _permits_xls(path)
        frame["year"] = year
        frames.append(frame)
    out = pd.concat(frames, ignore_index=True)
    out["cbsa"] = out["cbsa"].astype("int64")
    # The permit vintages themselves switch numbering partway through: Cleveland
    # is 17460 up to 2023 and 17410 in 2024. Left alone, the crosswalk picks up
    # the 2024 code and the annual join then matches only that one year, which
    # dropped Cleveland from tracks 4 and 5 entirely.
    out["cbsa"] = out["cbsa"].replace(_CBSA_RENUMBERED)
    # Take the name from the most recent vintage, not an arbitrary one. Merging
    # renumbered codes can pull an obsolete title forward ("Honolulu, HI" over
    # "Urban Honolulu, HI"), and the crosswalk matches on that title, so the
    # metro then fails to join at all.
    out = out.sort_values("year")
    out = out.groupby(["cbsa", "year"], as_index=False).agg(
        {
            "name": "last",
            "total": "sum",
            "units_1": "sum",
            "units_2": "sum",
            "units_3_4": "sum",
            "units_5plus": "sum",
            "structures_5plus": "sum",
        }
    )
    return out.sort_values(["cbsa", "year"]).reset_index(drop=True)


@functools.lru_cache(maxsize=1)
def population() -> pd.DataFrame:
    """CBSA resident population, Census vintage-2024 estimates (2020-2024)."""
    raw = pd.read_csv(fetch("pop_2020_2024"))
    raw = raw[raw["LSAD"].astype(str).str.contains("Statistical Area", na=False)]
    raw = raw.dropna(subset=["CBSA"])
    keep = [c for c in raw.columns if c.startswith("POPESTIMATE")]
    long = raw.melt(
        id_vars=["CBSA", "NAME"], value_vars=keep, var_name="year", value_name="population"
    )
    long["year"] = long["year"].str.replace("POPESTIMATE", "").astype(int)
    long = long.rename(columns={"CBSA": "cbsa", "NAME": "cbsa_name"})
    long["cbsa"] = long["cbsa"].astype("int64")
    return long.dropna(subset=["population"]).reset_index(drop=True)


def _zillow_key(name: str) -> tuple[str, str]:
    city, state = str(name).rsplit(",", 1)
    return city.split("-")[0].strip().lower(), state.strip().upper()


def _census_keys(name: str) -> list[tuple[str, str]]:
    clean = str(name).replace("*", "")
    if "," not in clean:
        return []
    city, states = clean.rsplit(",", 1)
    lead = city.split("-")[0].strip().lower()
    return [(lead, s.strip().upper()) for s in states.strip().split("-")]


@functools.lru_cache(maxsize=1)
def crosswalk() -> pd.DataFrame:
    """Map Zillow ``region_id`` to Census ``cbsa`` on lead city + state.

    Zillow labels metros "Lead City, ST"; Census uses the full CBSA title
    ("Allentown-Bethlehem-Easton, PA-NJ"). Matching the lead city against the
    first component of the CBSA title, requiring the Zillow state to appear in
    the CBSA's state list, is unambiguous for large metros and simply fails to
    match many micropolitan areas. Coverage is reported rather than patched: see
    :func:`vintagerisk.validate.crosswalk_report`.
    """
    # Match against EVERY title a CBSA has carried, not one per code. Census
    # renames metros mid-series (Honolulu became Urban Honolulu in 2014), and
    # taking a single title lost whichever metros Zillow labels by the other one.
    census = permits()[["cbsa", "name", "year"]].drop_duplicates(["cbsa", "name"])
    lookup: dict[tuple[str, str], int] = {}
    for cbsa, name, _year in census.sort_values("year", ascending=False).itertuples(index=False):
        for key in _census_keys(name):
            lookup.setdefault(key, int(cbsa))

    metros = metro_panel()[["region_id", "metro", "state", "size_rank"]].drop_duplicates("region_id")
    metros = metros.copy()
    metros["cbsa"] = [lookup.get(_zillow_key(m)) for m in metros["metro"]]
    return metros.dropna(subset=["cbsa"]).astype({"cbsa": "int64"}).reset_index(drop=True)


def _runs(missing: pd.DatetimeIndex) -> int:
    """Longest run of consecutive missing months in ``missing``."""
    if len(missing) == 0:
        return 0
    steps = missing.to_series().diff().dt.days.fillna(999)
    run = best = 1
    for step in steps.iloc[1:]:
        run = run + 1 if step <= 31 else 1
        best = max(best, run)
    return best


@functools.lru_cache(maxsize=1)
def gap_report() -> dict:
    """How much of the price panel is missing, and in what shape.

    Zillow omits a month when it cannot estimate one. This happens in large
    metros too (Dallas has no 2004-03), so no track may assume contiguity.
    """
    panel = metro_panel()
    gap_months = gap_metros = max_run = 0
    for _, grp in panel.dropna(subset=["median_price"]).groupby("region_id"):
        months = pd.DatetimeIndex(grp["date"].sort_values())
        full = pd.date_range(months[0], months[-1], freq="ME")
        missing = full.difference(months)
        if len(missing):
            gap_months += len(missing)
            gap_metros += 1
            max_run = max(max_run, _runs(missing))
    total = int(panel["median_price"].notna().sum()) + gap_months
    return {
        "gap_months": gap_months,
        "gap_metros": gap_metros,
        "max_run": max_run,
        "share_of_rows": gap_months / total if total else 0.0,
    }


@functools.lru_cache(maxsize=1)
def regular_panel() -> pd.DataFrame:
    """:func:`metro_panel` reindexed to a contiguous month grid per metro.

    Interior gaps are filled by linear interpolation and flagged in
    ``price_interpolated`` / ``rent_interpolated``; nothing is extrapolated
    beyond a metro's first and last observation. Every track that differences
    month over month uses this frame, so the interpolation decision is made once
    and is inspectable, rather than being re-improvised per track.
    """
    panel = metro_panel()

    # Build the full metro-by-month grid in one reindex rather than looping over
    # 900 metros in Python. Each metro spans only its own observed range, so the
    # grid is the union of per-metro date ranges, not a global cross product.
    spans = panel.groupby("region_id")["date"].agg(["min", "max"])
    frames = [
        pd.DataFrame(
            {"region_id": region_id, "date": pd.date_range(lo, hi, freq="ME")}
        )
        for region_id, (lo, hi) in spans.iterrows()
    ]
    grid = pd.concat(frames, ignore_index=True)

    merged = grid.merge(panel, on=["region_id", "date"], how="left")
    merged = merged.sort_values(["region_id", "date"]).reset_index(drop=True)

    grouped = merged.groupby("region_id", sort=False)
    for col in ["metro", "state", "size_rank"]:
        merged[col] = grouped[col].ffill()
        merged[col] = merged.groupby("region_id", sort=False)[col].bfill()
    merged["size_rank"] = merged["size_rank"].astype("int64")

    for col, flag in [
        ("median_price", "price_interpolated"),
        ("median_rent", "rent_interpolated"),
    ]:
        observed = merged[col].notna()
        by_metro = merged.groupby("region_id", sort=False)[col]
        # Interior means "between this metro's first and last observation of this
        # column". Nothing outside that range is ever filled.
        first_seen = by_metro.transform(lambda s: s.notna().cummax())
        last_seen = by_metro.transform(lambda s: s.notna()[::-1].cummax()[::-1])
        interior = first_seen.astype(bool) & last_seen.astype(bool)
        merged[flag] = interior & ~observed
        filled = merged.set_index("date").groupby("region_id", sort=False)[col].transform(
            lambda s: s.interpolate(method="time")
        )
        merged[col] = np.where(interior, filled.to_numpy(), merged[col].to_numpy())

    flags = merged[["region_id", "date", "price_interpolated", "rent_interpolated"]]
    return prop.validate(merged).merge(flags, on=prop.KEY_COLUMNS, how="left")


_FMR_ALIASES = {
    "fmr2": ["fmr2", "FMR_2Bed"],
    "pop": ["pop2010", "pop2000"],
    "cbsa_raw": ["Metro_code", "metro_code"],
    "county_fips": ["fips2010", "fips2000", "FIPS", "fips", "stco"],
    "areaname": ["Areaname", "areaname", "MSAName"],
}


def _pick(frame: pd.DataFrame, names) -> pd.Series | None:
    """First column present from ``names``.

    HUD ships eleven different column layouts across eleven FMR vintages, so
    every field is resolved by alias rather than by position or by year.
    """
    for name in names:
        if name in frame.columns:
            return frame[name]
    return None


def _cbsa_from_metro_code(code) -> float:
    """HUD packs the CBSA into codes like ``METRO33860M33860``; pull it out.

    Early vintages instead carry a bare numeric MSA code that is *not* a CBSA
    code, so those rows return NaN rather than a wrong join key.
    """
    text = str(code)
    match = re.search(r"METRO(\d{5})", text)
    return float(match.group(1)) if match else np.nan


@functools.lru_cache(maxsize=1)
def fmr_metro() -> pd.DataFrame:
    """Annual metro 2-bedroom Fair Market Rent, 2005-2015, population weighted.

    HUD publishes FMR at county (and sub-county) level with eleven different
    column layouts across these eleven vintages, so every field is resolved by
    alias rather than position. Counties are aggregated to CBSA weighting by the
    population column that vintage carries.

    FMR IS NOT A MARKET RENT INDEX. It is an administrative 40th-percentile
    estimate used to set housing voucher payment standards, it is revised on its
    own schedule, and its level sits below market medians. It is used here only
    to reach years ZORI cannot, it is never pooled with ZORI in one series, and
    :func:`vintagerisk.validate.fmr_vs_zori` reports how far the two agree in
    the single year they overlap.
    """
    frames = []
    for year in FMR_YEARS:
        raw = pd.read_csv(fetch(f"fmr_{year}"), encoding="latin-1", low_memory=False)
        rent = _pick(raw, _FMR_ALIASES["fmr2"])
        pop = _pick(raw, _FMR_ALIASES["pop"])
        code = _pick(raw, _FMR_ALIASES["cbsa_raw"])
        if rent is None or pop is None or code is None:
            continue
        frame = pd.DataFrame(
            {
                "year": year,
                "cbsa": code.map(_cbsa_from_metro_code),
                "fmr_2br": pd.to_numeric(rent, errors="coerce"),
                "pop": pd.to_numeric(pop, errors="coerce"),
            }
        ).dropna()
        frame = frame[(frame["fmr_2br"] > 0) & (frame["pop"] > 0)]
        frames.append(frame)

    stacked = pd.concat(frames, ignore_index=True)
    stacked["weighted"] = stacked["fmr_2br"] * stacked["pop"]
    out = (
        stacked.groupby(["cbsa", "year"])
        .agg(weighted=("weighted", "sum"), pop=("pop", "sum"), n_counties=("fmr_2br", "size"))
        .reset_index()
    )
    out["fmr_2br"] = out["weighted"] / out["pop"]
    out["cbsa"] = out["cbsa"].astype("int64")
    # Same pre-2013 CBSA numbering as `county_to_cbsa`. Missing this here removed
    # Los Angeles and Cleveland from the FMR-extended rent series, and so from
    # every crash-cohort result in track 8, while the county map was already fixed.
    out["cbsa"] = out["cbsa"].replace(_CBSA_RENUMBERED)
    return out[["cbsa", "year", "fmr_2br", "n_counties"]].sort_values(["cbsa", "year"])


@functools.lru_cache(maxsize=1)
def wrluri() -> pd.DataFrame:
    """Wharton Residential Land Use Regulatory Index, 2018 wave, by CBSA.

    A direct survey-based measure of how restrictive local land-use regulation
    is, which is what track 4's permits-per-capita grouping was standing in for.
    Community-level responses are aggregated to CBSA using the survey's own
    ``weight_cbsa`` so the metro value reflects the sampling design rather than
    treating every responding municipality as equally representative.
    """
    raw = pd.read_stata(fetch("wrluri"), columns=["cbsacode18", "cbsatitle18", "WRLURI18", "weight_cbsa"])
    raw = raw.dropna(subset=["cbsacode18", "WRLURI18"])
    raw = raw[raw["weight_cbsa"] > 0]
    raw["wx"] = raw["WRLURI18"] * raw["weight_cbsa"]
    out = (
        raw.groupby(["cbsacode18", "cbsatitle18"])
        .agg(wx=("wx", "sum"), w=("weight_cbsa", "sum"), n_communities=("WRLURI18", "size"))
        .reset_index()
    )
    out["wrluri"] = out["wx"] / out["w"]
    out = out.rename(columns={"cbsacode18": "cbsa", "cbsatitle18": "cbsa_title"})
    out["cbsa"] = out["cbsa"].astype(float).astype("int64")
    return out[["cbsa", "cbsa_title", "wrluri", "n_communities"]].sort_values("cbsa")


@functools.lru_cache(maxsize=1)
def long_rent_series() -> pd.DataFrame:
    """Monthly metro rent from 2006 to 2024, spliced from FMR and ZORI.

    ZORI begins 2015, which confines every rent-dependent result in this repo to
    one regime. HUD's Fair Market Rents reach back to 2006 but are an
    administrative 40th-percentile estimate: in the single overlapping year they
    run about 16% below ZORI, and the gap is metro-specific (New York 0.61,
    Philadelphia 0.91). Using FMR levels directly would therefore distort exactly
    the cross-metro ranking that the price-to-rent rule is tested on.

    So FMR is used for SHAPE ONLY. Each metro's pre-2015 rent is its FMR path
    rescaled by that metro's own 2015 FMR-to-ZORI ratio, which cancels the level
    bias entirely and leaves only FMR's growth rate load-bearing. From 2015
    onward the series is ZORI itself. The scale factor is fixed at the splice
    month rather than on a yearly average, which makes the join exactly
    continuous; :func:`vintagerisk.validate.splice_report` verifies it.

    Coverage begins 2006-06 rather than 2006-01, because the earliest usable FMR
    vintage anchors at mid-2006 and nothing is extrapolated behind it.

    THE UNTESTED ASSUMPTION, stated plainly: that FMR growth tracks market rent
    growth. One overlapping year is not enough to check it, and no other
    reachable series covers the gap. Everything built on this frame is labelled
    accordingly and is never pooled with ZORI-only results.
    """
    fmr = fmr_metro().rename(columns={"fmr_2br": "shape"})
    return anchored_rent_history(fmr[["cbsa", "year", "shape"]], "fmr_anchored")


def anchored_rent_history(annual: pd.DataFrame, label: str) -> pd.DataFrame:
    """Splice an annual rent SHAPE onto ZORI, anchored at each metro's splice month.

    ``annual`` holds ``cbsa``, ``year`` and ``shape``: any annual rent-like series
    whose level is ignored and whose growth is kept. Annual points sit at June
    30 and are interpolated monthly; each metro's path is rescaled so it meets
    its own first ZORI month exactly, and ZORI is used from there on. Pre-splice
    months carry ``rent_source = label``.

    Shared by :func:`long_rent_series` (FMR shape) and track 12 (ACS shape) so
    that the two rent histories differ ONLY in the series supplying the shape.
    A second copy of this loop would be exactly the kind of parallel
    implementation that drifted apart in tracks 2 and 8.
    """
    xw = crosswalk()[["region_id", "cbsa"]]
    shaped = annual.merge(xw, on="cbsa")

    panel = regular_panel()
    zori = panel.dropna(subset=["median_rent"])[["region_id", "date", "median_rent"]]
    # Anchor exactly at the splice month, not on an annual mean. Rents moved
    # through 2015, so scaling to the year's average left a 2-6% step at the
    # boundary; matching the boundary month itself removes it by construction.
    #
    # The splice month is per metro, not global. ZORI coverage begins at
    # different dates: Springfield starts 2015-02 and Syracuse 2016-01, and a
    # fixed 2015-01 anchor silently excluded every such metro from the whole
    # FMR-extended series. Each metro anchors at its own first ZORI month, and
    # metros whose ZORI begins after FMR ends are excluded explicitly rather
    # than by an unnoticed inner join.
    first_zori = zori.sort_values("date").drop_duplicates("region_id", keep="first")
    fmr_end = pd.Timestamp("2015-06-30")
    usable = first_zori[first_zori["date"] <= fmr_end]
    anchor = usable.set_index("region_id")["median_rent"]
    anchor_month = usable.set_index("region_id")["date"]

    labels = panel[["region_id", "metro", "state", "size_rank"]].drop_duplicates("region_id")
    out = []
    for region_id, grp in shaped.groupby("region_id"):
        if region_id not in anchor.index:
            continue
        splice = anchor_month.loc[region_id]
        months = pd.date_range("2006-01-31", splice, freq="ME")
        points = grp.set_index(pd.to_datetime(grp["year"].astype(str) + "-06-30"))["shape"]
        points = points.sort_index()
        joined = points.reindex(points.index.union(months)).interpolate(method="time")
        path = joined.reindex(months).dropna()
        if splice not in path.index or path.loc[splice] <= 0:
            continue
        scaled = path * (float(anchor.loc[region_id]) / float(path.loc[splice]))
        scaled = scaled[scaled.index < splice]
        if scaled.empty:
            continue
        out.append(
            pd.DataFrame(
                {
                    "region_id": region_id,
                    "date": scaled.index,
                    "rent": scaled.to_numpy(float),
                    "rent_source": label,
                }
            )
        )
    pre_frame = pd.concat(out, ignore_index=True)
    post = zori.rename(columns={"median_rent": "rent"}).assign(rent_source="zori")

    spliced = pd.concat([pre_frame, post], ignore_index=True)
    spliced = spliced[spliced["region_id"].isin(set(pre_frame["region_id"]))]
    spliced = spliced.merge(labels, on="region_id", how="left")
    return spliced.sort_values(["region_id", "date"]).reset_index(drop=True)


@functools.lru_cache(maxsize=1)
def acs_metro() -> pd.DataFrame:
    """ACS 5-year metro median gross rent and median household income.

    ONE CROSS-SECTION, vintage roughly 2019 (its gross rent sits at 0.99 of ZORI
    in 2019 and drifts away in both directions, which is how the vintage was
    dated). This is the metro income series the ROADMAP called unreachable, and
    it is genuinely useful, but a single snapshot cannot support track 3's
    original design: testing whether a stretched price-to-income ratio predicts
    future growth needs the ratio to vary over time, and here it does not vary
    at all.

    What one cross-section CAN do is check whether the measure track 3 used
    instead ranks metros the way price-to-income would. See
    :func:`vintagerisk.validate.stretch_vs_price_to_income`. The answer is
    that it does not, which is a finding rather than a formality.

    Note also that ACS gross rent includes utilities and covers the whole
    occupied rental stock, including long-tenured below-market leases, while
    ZORI is an asking-rent index. They are not the same construct even where
    their levels happen to coincide.
    """
    raw = pd.read_csv(fetch("acs_burden"))
    raw = raw.dropna(subset=["cbsa_num"])
    out = pd.DataFrame(
        {
            "cbsa": raw["cbsa_num"].astype(float).astype("int64"),
            "acs_median_gross_rent": pd.to_numeric(raw["median_gross_rent"], errors="coerce"),
            "acs_median_household_income": pd.to_numeric(
                raw["median_household_income"], errors="coerce"
            ),
            "renter_households": pd.to_numeric(raw["total_renter_households"], errors="coerce"),
        }
    )
    return out.dropna().drop_duplicates("cbsa").reset_index(drop=True)


#: CBSA codes retired in the 2013 OMB delineation, mapped to their current
#: replacements. HUD's 2015 FMR file still carries the older numbering while the
#: Census permit tables use the newer, so a raw join loses whichever metros were
#: renumbered. That silently dropped Los Angeles (the second largest metro in the
#: panel), Cleveland and Honolulu from every wage-based result until the gap
#: showed up as a blank cell in a metro comparison.
_CBSA_RENUMBERED = {
    31100: 31080,  # Los Angeles-Long Beach-Santa Ana -> -Anaheim
    17460: 17410,  # Cleveland-Elyria-Mentor -> Cleveland-Elyria
    26180: 46520,  # Honolulu -> Urban Honolulu
    # Santa Barbara-Santa Maria-Goleta -> Santa Maria-Santa Barbara. This entry
    # used to read 42200 -> 42220, which is backwards: 42200 IS the current
    # Santa Barbara code and 42220 is Santa Rosa, so it folded Santa Barbara's
    # permits into Santa Rosa's (2016: 842 + 919) and removed Santa Maria, CA
    # from the crosswalk entirely. Both metros rank outside the top 100, so the
    # coverage audit never saw it; track 12's duplicate-key guard did, because
    # ACS carries both codes in the same year.
    42060: 42200,
    # Four more retired codes, found when track 12 asked why North Port (a top-
    # 100 metro) had no 2009 ACS row. HUD keeps the old Bloomington and
    # Lafayette codes in every FMR vintage, so the QCEW county map inherited
    # them and both metros failed the wage join. North Port carried three codes
    # in ten FMR vintages (42260, then 14600, then 35840), so its FMR history
    # began in 2011 and track 8 simulated it as a 2011 purchase in the "2006"
    # cohort. Fort Walton Beach swapped its title order and code in 2011.
    42260: 35840,  # Sarasota-Bradenton-Venice -> North Port-Sarasota-Bradenton
    14600: 35840,  # Bradenton-Sarasota-Venice -> North Port-Sarasota-Bradenton
    14060: 14010,  # Bloomington-Normal, IL -> Bloomington, IL
    29140: 29200,  # Lafayette, IN -> Lafayette-West Lafayette, IN
    23020: 18880,  # Fort Walton Beach-Crestview-Destin -> Crestview-Fort Walton Beach-Destin
    19380: 19430,  # Dayton -> Dayton-Kettering
}


@functools.lru_cache(maxsize=1)
def county_to_cbsa() -> pd.DataFrame:
    """County FIPS to CBSA, taken from HUD's own FMR area coding.

    HUD tags every county with either ``METRO#####...`` or ``NCNTY...``, so the
    metro membership is already in a source this repo pins rather than needing a
    separate crosswalk file. Non-metro counties resolve to NaN and are dropped,
    which is correct: they belong to no CBSA and must not be folded into one.
    """
    raw = pd.read_csv(fetch("fmr_2015"), encoding="latin-1", low_memory=False)
    fips = raw["fips2010"].astype("Int64").astype(str).str.zfill(10).str[:5]
    frame = pd.DataFrame({"county_fips": fips, "cbsa": raw["Metro_code"].map(_cbsa_from_metro_code)})
    frame = frame.dropna().astype({"cbsa": "int64"})
    frame["cbsa"] = frame["cbsa"].replace(_CBSA_RENUMBERED)
    return frame.drop_duplicates("county_fips")


@functools.lru_cache(maxsize=1)
def qcew_metro() -> pd.DataFrame:
    """Metro average annual pay per covered worker, 2000-2021 (BLS QCEW).

    Counties are filtered to the total-covered, all-industry, all-ownership
    aggregation (``agglvl_code`` 70) and rolled up to CBSA weighted by average
    employment, so a metro's wage is its actual payroll divided by its actual
    covered headcount rather than an unweighted mean of its counties.

    WHAT THIS IS. Average annual pay per covered *worker*. It is not median
    household income: it is a mean rather than a median, it is per worker rather
    than per household, and it excludes the self-employed and most farm labour.
    Mean-versus-median matters most, since wage growth has been top-heavy, so
    this series very likely grows faster than the median household's income.

    WHY IT IS STILL THE RIGHT SERIES HERE. It is the only reachable measure of
    local income that varies across BOTH metro and year, which is exactly what
    the ACS snapshot could not provide. Tracks 9 and 10 therefore report ratios
    against *wages*, named as such, rather than dressing this up as household
    income.
    """
    frames = []
    for year in QCEW_YEARS:
        raw = pd.read_csv(
            fetch(f"qcew_{year}"),
            usecols=[
                "area_fips",
                "own_code",
                "industry_code",
                "agglvl_code",
                "year",
                "annual_avg_emplvl",
                "avg_annual_pay",
            ],
            dtype={"area_fips": str},
            low_memory=False,
        )
        # The 2021 vintage upstream has a header row repeated inside the file,
        # which makes pandas type the whole thing as strings. An integer filter
        # then matches nothing and silently drops the entire year. Coerce first,
        # then filter, so a malformed row is dropped instead of a whole vintage.
        for col in ["own_code", "agglvl_code", "annual_avg_emplvl", "avg_annual_pay", "year"]:
            raw[col] = pd.to_numeric(raw[col], errors="coerce")
        raw = raw.dropna(subset=["agglvl_code", "own_code", "year"])
        county = raw[(raw["agglvl_code"] == 70) & (raw["own_code"] == 0)]
        county = county[(county["annual_avg_emplvl"] > 0) & (county["avg_annual_pay"] > 0)]
        if county.empty:
            raise ValueError(f"qcew_{year}: no county-level rows survived parsing")
        # The same 2021 vintage is the file concatenated with itself, so every
        # county appears twice and the naive rollup doubled that year's
        # employment. One row per county per year is the invariant; enforce it
        # for every vintage rather than special-casing the one that broke.
        county = county.drop_duplicates(subset=["area_fips"])
        frames.append(
            pd.DataFrame(
                {
                    "county_fips": county["area_fips"].str.zfill(5),
                    "year": int(year),
                    "employment": county["annual_avg_emplvl"].astype(float),
                    "avg_annual_pay": county["avg_annual_pay"].astype(float),
                }
            )
        )
    stacked = pd.concat(frames, ignore_index=True)
    stacked = stacked.merge(county_to_cbsa(), on="county_fips", how="inner")
    stacked["payroll"] = stacked["employment"] * stacked["avg_annual_pay"]

    out = (
        stacked.groupby(["cbsa", "year"])
        .agg(payroll=("payroll", "sum"), employment=("employment", "sum"), n_counties=("county_fips", "size"))
        .reset_index()
    )
    out["avg_annual_wage"] = out["payroll"] / out["employment"]
    counts = out.groupby("cbsa")["year"].nunique()
    if counts.max() != len(QCEW_YEARS) and not counts.empty:
        pass  # metros legitimately enter and leave; only duplication is fatal
    if out.duplicated(subset=["cbsa", "year"]).any():  # pragma: no cover
        raise ValueError("qcew_metro produced duplicate (cbsa, year) rows")
    return out[["cbsa", "year", "avg_annual_wage", "employment", "n_counties"]].sort_values(
        ["cbsa", "year"]
    )


@functools.lru_cache(maxsize=1)
def acs_annual() -> pd.DataFrame:
    """ACS 1-year metro median gross rent and median household income, 2009-2023.

    One row per CBSA and survey year, nominal dollars of that year. This is the
    annual counterpart of :func:`acs_metro`'s single 5-year snapshot, and it is
    what lets track 12 do the two things the ROADMAP said could not be done:
    test FMR's growth against a second pre-2015 rent series, and swap a median
    household income into track 10's denominator.

    WHAT IT IS AND IS NOT. ACS gross rent is contract rent plus utilities over
    the whole occupied rental stock, sitting tenants included, so it moves more
    slowly than an asking-rent index like ZORI. 1-year estimates exist only for
    areas above 65,000 people and carry sampling error, which is largest for
    small metros and in year-on-year changes. Track 12 benchmarks it against
    ZORI where both exist before using it as a yardstick anywhere else.

    2020 IS ABSENT UPSTREAM (no standard 1-year release), and is never filled
    here; tracks that need a continuous path bridge it themselves and say so.
    Pre-2013 vintages use the older CBSA numbering, so the same renumbering map
    as every other CBSA-keyed source is applied before anything is joined.
    """
    def _one(key: str, column: str, value_name: str) -> pd.DataFrame:
        raw = pd.read_csv(fetch(key), dtype={"GEOID": str}, encoding="latin-1")
        frame = pd.DataFrame(
            {
                "cbsa": pd.to_numeric(raw["GEOID"], errors="coerce"),
                "year": pd.to_numeric(raw["year"], errors="coerce"),
                value_name: pd.to_numeric(raw[column], errors="coerce"),
            }
        ).dropna()
        frame = frame[frame[value_name] > 0].astype({"cbsa": "int64", "year": "int64"})
        frame["cbsa"] = frame["cbsa"].replace(_CBSA_RENUMBERED)
        # A renumbered code can collide with its successor in no vintage here,
        # but enforce the invariant rather than trusting it.
        if frame.duplicated(subset=["cbsa", "year"]).any():  # pragma: no cover
            raise ValueError(f"{key}: duplicate (cbsa, year) rows after renumbering")
        return frame

    rent = _one("acs1_gross_rent", "B25064_001", "acs1_gross_rent")
    income = _one("acs1_household_income", "B19013_001", "acs1_household_income")
    out = rent.merge(income, on=["cbsa", "year"], how="outer")
    unexpected = set(out["year"]) - set(ACS1_YEARS)
    if unexpected:
        raise ValueError(f"acs_annual: unexpected survey years {sorted(unexpected)}")
    return out.sort_values(["cbsa", "year"]).reset_index(drop=True)


@functools.lru_cache(maxsize=1)
def jst_panel() -> pd.DataFrame:
    """Long-run international house prices and rental yields, 1870-2016.

    The Jorda-Schularick-Taylor Macrohistory Database, 17 countries. This is the
    only source here that supplies the era variation the US panel structurally
    cannot: Zillow begins in 2000, so every US result covers at most two and a
    half decades, while this reaches back through two world wars, the Depression,
    and the post-war housing booms.

    Columns of interest. ``hpnom`` is a nominal house price index (1990 = 100).
    ``housing_rent_yd`` is the rental yield, rent over price, so its reciprocal
    is the price-to-rent multiple that tracks 2 and 8 test on US data.

    A NAMING TRAP worth flagging: ``rent_ipolated`` is NOT a rent series. It is a
    binary flag marking years where the yield was interpolated across wartime
    gaps, and it is non-null for only 29 observations. Reading it as rent would
    silently produce a four-country panel of ones.

    LICENSING. Unlike everything else here, this source is CC BY-NC-SA 4.0:
    non-commercial and share-alike. It is not redistributed, and
    ``scripts/export_data.py`` deliberately excludes it.
    """
    raw = pd.read_excel(fetch("jst_r4"), sheet_name="Data")
    frame = raw[
        ["year", "country", "iso", "hpnom", "housing_rent_yd", "cpi", "rgdppc", "pop", "housing_tr"]
    ].copy()
    frame = frame.rename(
        columns={"hpnom": "house_price", "housing_rent_yd": "rental_yield", "housing_tr": "housing_total_return"}
    )
    frame = frame[frame["year"] >= JST_MIN_YEAR]
    frame["price_to_rent"] = 1.0 / frame["rental_yield"].where(frame["rental_yield"] > 0)
    # Deflate to a constant-price index per country so cross-era growth is real.
    frame = frame.sort_values(["country", "year"])
    frame["real_house_price"] = frame["house_price"] / frame["cpi"]
    return frame.reset_index(drop=True)
