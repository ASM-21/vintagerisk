"""Per-metro evidence briefs: what this repo can and cannot tell one buyer.

Every track here reports distributions. A reader with an actual decision has a
metro, and translating "the median metro did X" into "your metro" is exactly
where careful work usually gets misused. This module does that translation
explicitly, so the caveats travel attached to the numbers instead of living in a
document nobody opens.

THREE RULES THIS MODULE FOLLOWS.

Every figure is sourced. Each line says which track produced it, so a reader can
go check the method rather than trusting a summary.

Predictive claims carry their own weakness. Track 10's reversion coefficient has
an R-squared of 0.13; a brief that quotes the coefficient without the R-squared
is worse than one that says nothing, because it converts a weak signal into an
apparent forecast.

Nothing here is a recommendation. The synthesis found that metro *identity*
decays badly across regimes: a 2015 buyer's ranking correlates 0.27 with a 2022
buyer's. So the brief reports where a metro stands and what happened to past
buyers there, and refuses to say what will happen next.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from . import ingest
from . import property as prop
from .tracks import t02_rent_vs_buy as t02
from .tracks import t03_stretch_reversion as t03
from .tracks import t09_affordability as t09
from .tracks import t10_price_to_wage as t10


class MetroNotFound(LookupError):
    """Raised when a metro name cannot be resolved, with near matches attached."""


def available_metros() -> pd.DataFrame:
    """Every metro in the shared panel, with size rank and coverage."""
    panel = ingest.regular_panel()
    return (
        panel.groupby(["region_id", "metro", "state"])
        .agg(
            size_rank=("size_rank", "first"),
            first_month=("date", "min"),
            last_month=("date", "max"),
            has_rent=("median_rent", lambda s: bool(s.notna().any())),
        )
        .reset_index()
        .sort_values("size_rank")
    )


def resolve_metro(query: str) -> str:
    """Match a loose name like ``austin`` to the panel's exact label.

    Exact match wins, then prefix, then substring. Ambiguity raises rather than
    silently picking one, because quietly reporting Portland, ME to someone who
    meant Portland, OR is worse than an error.
    """
    metros = available_metros()
    names = metros["metro"].tolist()
    lowered = query.strip().lower()

    exact = [n for n in names if n.lower() == lowered]
    if exact:
        return exact[0]
    prefix = [n for n in names if n.lower().startswith(lowered)]
    if len(prefix) == 1:
        return prefix[0]
    contains = [n for n in names if lowered in n.lower()]
    candidates = prefix or contains
    if len(candidates) == 1:
        return candidates[0]
    if not candidates:
        import difflib

        close = difflib.get_close_matches(query, names, n=5, cutoff=0.5)
        raise MetroNotFound(
            f"no metro matching {query!r}." + (f" Did you mean: {', '.join(close)}?" if close else "")
        )
    ranked = metros[metros["metro"].isin(candidates)].nsmallest(6, "size_rank")["metro"].tolist()
    raise MetroNotFound(f"{query!r} matches {len(candidates)} metros, e.g. {', '.join(ranked)}")


@dataclass
class Line:
    """One reported figure, with its provenance and its weakness."""

    label: str
    value: str
    track: str
    caveat: str = ""


@dataclass
class MetroBrief:
    metro: str
    region_id: int
    size_rank: int
    as_of: str
    sections: dict[str, list[Line]] = field(default_factory=dict)
    notes: list[str] = field(default_factory=list)

    def to_markdown(self) -> str:
        out = [f"# {self.metro}", "", f"Size rank {self.size_rank}, data through {self.as_of}.", ""]
        for name, lines in self.sections.items():
            if not lines:
                continue
            out.append(f"## {name}")
            out.append("")
            out.append("| Measure | Value | Source | Caveat |")
            out.append("|---|---|---|---|")
            for line in lines:
                out.append(
                    f"| {line.label} | {line.value} | {line.track} | {line.caveat or ''} |"
                )
            out.append("")
        if self.notes:
            out.append("## What this brief will not tell you")
            out.append("")
            for note in self.notes:
                out.append(f"- {note}")
            out.append("")
        return "\n".join(out)

    def to_dict(self) -> dict:
        return {
            "metro": self.metro,
            "region_id": self.region_id,
            "size_rank": self.size_rank,
            "as_of": self.as_of,
            "sections": {
                name: [vars(line) for line in lines] for name, lines in self.sections.items()
            },
            "notes": self.notes,
        }


def _percentile(series: pd.Series, value: float) -> float:
    clean = series.dropna()
    return float((clean <= value).mean()) if len(clean) else np.nan


def _valuation_section(panel: pd.DataFrame, metro: str, latest: pd.Timestamp) -> list[Line]:
    lines: list[Line] = []
    here = panel[panel["metro"] == metro].sort_values("date")
    current = here[here["date"] == latest]
    if current.empty or current["median_price"].isna().all():
        return lines

    price = float(current["median_price"].iloc[0])
    lines.append(Line("Median home value", f"${price:,.0f}", "track 1 (Zillow ZHVI)"))

    rent = current["median_rent"].iloc[0]
    if pd.notna(rent):
        multiple = price / (12.0 * float(rent))
        cross = panel[panel["date"] == latest]
        cross_multiple = prop.price_to_rent(cross)
        lines.append(Line("Median rent", f"${float(rent):,.0f}/mo", "track 1 (Zillow ZORI)"))
        lines.append(
            Line(
                "Price-to-rent multiple",
                f"{multiple:.1f}x",
                "track 2",
                f"{_percentile(cross_multiple, multiple):.0%} of metros are cheaper on this measure",
            )
        )
        own_series = prop.price_to_rent(here)
        own = own_series.dropna()
        if len(own) > 24:
            # Date the window from the first month with a rent, not from the
            # panel start: quoting "since 2000" for a series that begins in 2015
            # overstates the history behind the percentile.
            first = here.loc[own_series.notna(), "date"].min()
            lines.append(
                Line(
                    "Versus its own history",
                    f"{_percentile(own, multiple):.0%} percentile since {first:%Y}",
                    "track 2",
                    "rent history begins 2015, so this covers one regime only",
                )
            )
    return lines


def _stretch_section(metro: str) -> list[Line]:
    lines: list[Line] = []
    obs = t03.build_observations()
    here = obs[obs["metro"] == metro].dropna(subset=["stretch"]).sort_values("date")
    if here.empty:
        return lines
    latest = here.iloc[-1]
    cross = obs[obs["date"] == latest["date"]]["stretch"]
    lines.append(
        Line(
            "Price vs its own trend",
            f"{np.exp(latest['stretch']) - 1:+.0%}",
            "track 3",
            f"{_percentile(cross, latest['stretch']):.0%} of metros are less stretched",
        )
    )

    frame = t10.price_to_wage_panel()
    mine = frame[frame["metro"] == metro].sort_values("year")
    if not mine.empty:
        latest_row = mine.iloc[-1]
        lines.append(
            Line(
                "Price-to-wage ratio",
                f"{latest_row['price_to_wage']:.1f}x average annual wage",
                "track 10",
                "wage is a mean per covered worker, not median household income",
            )
        )
        deviation = t10.expanding_deviation(mine.assign(region_id=latest_row["region_id"]), "log_ptw")
        recent = deviation.dropna()
        if len(recent):
            gap = float(recent.iloc[-1])
            lines.append(
                Line(
                    "Versus its own price-to-wage norm",
                    f"{np.exp(gap) - 1:+.0%}",
                    "track 10",
                    "reversion coefficient is -0.22 at 5y but explains only 38% of variance, "
                    "and the wage denominator adds almost nothing over price alone",
                )
            )
    return lines


def _affordability_section(metro: str) -> list[Line]:
    lines: list[Line] = []
    frame = t09.wage_panel()
    mine = frame[frame["metro"] == metro].sort_values("year")
    if mine.empty:
        return lines
    latest = mine.iloc[-1]
    lines.append(
        Line(
            "Annual payment as share of average wage",
            f"{latest['payment_to_wage']:.0%} ({int(latest['year'])})",
            "track 9",
            "20% down, 30-year fixed, principal and interest only",
        )
    )
    own = mine["payment_to_wage"]
    lines.append(
        Line(
            "Versus its own history",
            f"{_percentile(own, float(latest['payment_to_wage'])):.0%} percentile since {int(mine['year'].min())}",
            "track 9",
            "wage data ends 2021, before the 2022-2023 rate shock",
        )
    )
    peak_year = int(mine.loc[own.idxmax(), "year"])
    lines.append(Line("Least affordable year on record", str(peak_year), "track 9"))
    return lines


def _history_section(metro: str, assume: t02.BuyRentAssumptions) -> list[Line]:
    """What actually happened to past buyers here, which is the honest question."""
    lines: list[Line] = []
    from .tracks import t08_crash_cohorts as t08

    try:
        crash = t08.cohort_outcomes("2006-06-30", assume=assume)
        row = crash[crash["metro"] == metro]
        if not row.empty:
            entry = row.iloc[0]
            lines.append(
                Line(
                    "A 2006 buyer, 10 years on",
                    f"{'ahead' if entry['owner_won'] else 'behind'} by "
                    f"{abs(entry['final_advantage_pct_of_price']):.0%} of purchase price",
                    "track 8",
                    f"bought at {entry['price_to_rent_at_purchase']:.1f}x rent; "
                    f"prices fell {abs(entry['price_drawdown']):.0%} at worst",
                )
            )
    except (KeyError, ValueError):  # pragma: no cover
        pass

    try:
        boom = t02.cohort_outcomes(start="2015-06-30", assume=assume)
        row = boom[boom["metro"] == metro]
        if not row.empty:
            entry = row.iloc[0]
            lines.append(
                Line(
                    "A 2015 buyer, through 2024",
                    f"{'ahead' if entry['owner_won'] else 'behind'} by "
                    f"{abs(entry['final_advantage_pct_of_price']):.0%} of purchase price",
                    "track 2",
                    "98% of metros won in this cohort, so this says more about the era",
                )
            )
    except (KeyError, ValueError):  # pragma: no cover
        pass
    return lines


def _supply_section(metro: str) -> list[Line]:
    lines: list[Line] = []
    from .tracks import t04_t05_supply as t45

    try:
        annual = t45.annual_metro_frame()
    except Exception:  # pragma: no cover
        return lines
    mine = annual[annual["metro"] == metro]
    if mine.empty:
        return lines
    permits = float(mine["permits_per_1k"].mean())
    lines.append(
        Line(
            "Permits per 1,000 residents",
            f"{permits:.1f}/yr",
            "track 4",
            f"{_percentile(annual.groupby('metro')['permits_per_1k'].mean(), permits):.0%} "
            "of metros build less",
        )
    )
    wrluri = ingest.wrluri()
    cbsa = int(mine["cbsa"].iloc[0])
    match = wrluri[wrluri["cbsa"] == cbsa]
    if not match.empty:
        lines.append(
            Line(
                "Wharton zoning restrictiveness",
                f"{float(match['wrluri'].iloc[0]):+.2f}",
                "track 4",
                "higher is more restrictive; uncorrelated with permit volume (rho -0.008)",
            )
        )
    return lines


def metro_brief(
    query: str, assume: t02.BuyRentAssumptions | None = None
) -> MetroBrief:
    """Assemble the evidence this repo holds about one metro."""
    assume = assume or t02.BuyRentAssumptions()
    metro = resolve_metro(query)
    panel = ingest.regular_panel()
    here = panel[panel["metro"] == metro]
    latest = here["date"].max()
    identity = here.iloc[0]

    brief = MetroBrief(
        metro=metro,
        region_id=int(identity["region_id"]),
        size_rank=int(identity["size_rank"]),
        as_of=f"{latest:%B %Y}",
    )
    brief.sections = {
        "Where prices and rents stand": _valuation_section(panel, metro, latest),
        "How stretched it looks": _stretch_section(metro),
        "Affordability": _affordability_section(metro),
        "What happened to past buyers here": _history_section(metro, assume),
        "Supply and regulation": _supply_section(metro),
    }
    brief.notes = [
        "Whether buying beats renting is a property of the era far more than of the "
        "metro: 98% of metros rewarded a 2015 buyer and 15% rewarded a 2022 buyer.",
        "Which metros are the good ones does not persist. A 2015 buyer's ranking "
        "correlates 0.27 with a 2022 buyer's, so past relative performance is a weak "
        "guide to future relative performance.",
        "The valuation signals here are real but weak. Price-to-wage reversion "
        "explains 13% of three-year variation, and the income part of that ratio adds "
        "almost nothing over the price level alone.",
        "None of this is advice, and none of it forecasts. It reports where this "
        "metro stands and what past buyers here experienced.",
    ]
    return brief


def _cli() -> int:  # pragma: no cover - thin console-script wrapper
    """Console entry point, so ``metro-brief "Austin, TX"`` works after install."""
    import runpy
    import sys
    from pathlib import Path

    script = Path(__file__).resolve().parents[2] / "scripts" / "metro.py"
    sys.argv[0] = str(script)
    runpy.run_path(str(script), run_name="__main__")
    return 0


# --------------------------------------------------------------- comparison


def compare_metros(queries: list[str]) -> pd.DataFrame:
    """Side-by-side standings for several metros.

    The comparative question ("Austin or Raleigh?") is the one people actually
    have, and it is the one the synthesis found least supportable: a 2015 buyer's
    metro ranking correlates 0.27 with a 2022 buyer's. So this reports where the
    metros stand today and leaves the ranking to the reader, with
    :func:`ranking_persistence` attached so the decay is visible rather than
    filed away in a document.
    """
    metros = [resolve_metro(q) for q in queries]
    panel = ingest.regular_panel()
    latest = panel["date"].max()
    current = panel[panel["date"] == latest].copy()
    current["multiple"] = prop.price_to_rent(current)

    obs = t03.build_observations()
    stretch_now = obs[obs["date"] == obs["date"].max()].set_index("metro")["stretch"]
    # Use each metro's own most recent wage year, not the global latest: QCEW
    # coverage ends at different years for different metros, and taking the
    # global maximum silently blanks the ones that stop earlier.
    afford = t09.wage_panel().sort_values("year")
    afford_now = afford.drop_duplicates("metro", keep="last").set_index("metro")

    rows = []
    for metro in metros:
        row = current[current["metro"] == metro]
        if row.empty:
            continue
        entry = row.iloc[0]
        multiple = float(entry["multiple"]) if pd.notna(entry["multiple"]) else np.nan
        rows.append(
            {
                "metro": metro,
                "size_rank": int(entry["size_rank"]),
                "median_price": float(entry["median_price"]),
                "median_rent": float(entry["median_rent"]) if pd.notna(entry["median_rent"]) else np.nan,
                "price_to_rent": multiple,
                "price_to_rent_pctile": _percentile(current["multiple"], multiple),
                "vs_own_trend": float(np.exp(stretch_now.get(metro, np.nan)) - 1)
                if metro in stretch_now.index
                else np.nan,
                "payment_to_wage": float(afford_now.loc[metro, "payment_to_wage"])
                if metro in afford_now.index
                else np.nan,
                "payment_to_wage_year": int(afford_now.loc[metro, "year"])
                if metro in afford_now.index
                else None,
            }
        )
    return pd.DataFrame(rows).sort_values("price_to_rent").reset_index(drop=True)


def ranking_persistence() -> dict:
    """How much a metro ranking from one era survives into the next.

    Attached to every comparison so a reader sees the decay next to the ranking
    rather than after it.
    """
    early = t02.cohort_outcomes(start="2015-06-30").set_index("metro")
    late = t02.cohort_outcomes(start="2022-06-30", min_months=24).set_index("metro")
    shared = early.index.intersection(late.index)
    from scipy import stats as _stats

    rho = float(
        _stats.spearmanr(
            early.loc[shared, "final_advantage_pct_of_price"],
            late.loc[shared, "final_advantage_pct_of_price"],
        ).statistic
    )
    return {
        "n_shared_metros": int(len(shared)),
        "rho_2015_vs_2022_outcomes": rho,
        "reading": (
            f"a metro's outcome ranking for a 2015 buyer explains about "
            f"{rho**2:.0%} of its ranking for a 2022 buyer, so today's standings "
            "are a weak guide to tomorrow's"
        ),
    }


# ------------------------------------------------------------------ screening


def screen(
    max_price_to_rent: float = 15.0,
    min_size_rank: int = 200,
    max_price: float | None = None,
) -> pd.DataFrame:
    """Metros currently meeting a valuation screen.

    Deliberately narrow: the only screening rule this repo has actually tested is
    the price-to-rent multiple. Adding filters it has not tested would give the
    output an authority the evidence does not support.
    """
    panel = ingest.regular_panel()
    latest = panel["date"].max()
    current = panel[(panel["date"] == latest) & (panel["size_rank"] <= min_size_rank)].copy()
    current["price_to_rent"] = prop.price_to_rent(current)
    current = current.dropna(subset=["price_to_rent"])
    hits = current[current["price_to_rent"] <= max_price_to_rent]
    if max_price is not None:
        hits = hits[hits["median_price"] <= max_price]
    return (
        hits[["metro", "size_rank", "median_price", "median_rent", "price_to_rent"]]
        .sort_values("price_to_rent")
        .reset_index(drop=True)
    )


def screen_backtest(
    max_price_to_rent: float = 15.0,
    cohorts=("2006-06-30", "2015-06-30"),
    min_size_rank: int = 200,
) -> pd.DataFrame:
    """What this screen would have selected in the past, and how it did.

    A screener that shows only today's hits is asking to be trusted. This runs
    the identical rule at past dates and reports the realized owner-versus-renter
    outcome for the metros it picked against the ones it rejected, using the same
    simulation as tracks 2 and 8.
    """
    from .tracks import t08_crash_cohorts as t08

    rows = []
    for start in cohorts:
        if start < "2015":
            outcomes = t08.cohort_outcomes(start)
            source = "track 8 (10-year hold)"
        else:
            outcomes = t02.cohort_outcomes(start=start, min_size_rank=min_size_rank)
            source = "track 2 (held to 2024)"
        picked = outcomes[outcomes["price_to_rent_at_purchase"] <= max_price_to_rent]
        rejected = outcomes[outcomes["price_to_rent_at_purchase"] > max_price_to_rent]
        rows.append(
            {
                "cohort": start[:7],
                "source": source,
                "n_picked": len(picked),
                "n_rejected": len(rejected),
                "picked_win_rate": float(picked["owner_won"].mean()) if len(picked) else np.nan,
                "rejected_win_rate": float(rejected["owner_won"].mean()) if len(rejected) else np.nan,
                "picked_median_advantage": float(
                    picked["final_advantage_pct_of_price"].median()
                )
                if len(picked)
                else np.nan,
                "rejected_median_advantage": float(
                    rejected["final_advantage_pct_of_price"].median()
                )
                if len(rejected)
                else np.nan,
            }
        )
    frame = pd.DataFrame(rows)
    frame["win_rate_gap"] = frame["picked_win_rate"] - frame["rejected_win_rate"]
    return frame
