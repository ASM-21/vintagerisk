"""Who is missing from each analysis, and why.

Every bug found in the last two rounds was a join that silently dropped rows, and
none was caught by the test suite, because tests checked what was present rather
than what was absent. A frame with Los Angeles quietly missing looks exactly like
a frame without it.

This module inverts that. For each analysis frame it asks which of the largest
metros are absent and attributes each absence to a cause, so an unexplained gap
becomes a visible line rather than a number nobody computed. Two of the causes
below are legitimate and permanent; the rest indicate a broken join.

CAUSES

``no_price_upstream``  Zillow publishes no ZHVI for this metro at all. Dayton and
Poughkeepsie are rent-only in the source data, so every price-based analysis
correctly excludes them. Permanent and not a bug.

``no_rent_upstream``  No ZORI series, so rent-dependent tracks exclude it.
Permanent.

``failed_cbsa_join``  The metro exists in the panel but does not reach a CBSA
code, or reaches one the target table does not carry. This is the failure that
removed Los Angeles from the wage series and from the FMR-extended rents, and it
is always a bug.

``insufficient_history``  Real data, but not enough of it for that analysis's
window. Expected for young or short series.

``unexplained``  None of the above. Always investigated.
"""

from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

from . import ingest

#: Metros with no ZHVI price series upstream, verified in :func:`_upstream_gaps`.
#: Named here so their absence reads as a known property of the source rather
#: than as an unexplained gap in every report.
KNOWN_PRICE_GAPS = ("Dayton, OH", "Poughkeepsie, NY")


@dataclass
class FrameCoverage:
    name: str
    n_present: int
    top_n: int
    covered: float
    absences: dict[str, list[str]]

    @property
    def unexplained(self) -> list[str]:
        return self.absences.get("unexplained", [])

    def line(self) -> str:
        parts = [f"{k}={len(v)}" for k, v in sorted(self.absences.items()) if v]
        detail = ", ".join(parts) if parts else "complete"
        flag = "FAIL" if self.unexplained or self.absences.get("failed_cbsa_join") else "ok"
        return f"[{flag}] {self.name:<22} {self.covered:5.0%} of top {self.top_n}  ({detail})"


def _upstream_gaps() -> dict[str, set[str]]:
    """Metros the raw panel simply has no price or no rent for."""
    panel = ingest.regular_panel()
    grouped = panel.groupby("metro")
    return {
        "no_price_upstream": set(grouped["median_price"].apply(lambda s: not s.notna().any()).loc[lambda x: x].index),
        "no_rent_upstream": set(grouped["median_rent"].apply(lambda s: not s.notna().any()).loc[lambda x: x].index),
    }


def _cbsa_reachable() -> set[str]:
    return set(ingest.crosswalk()["metro"])


def _rent_starts_after_fmr_ends() -> set[str]:
    """Metros whose ZORI begins after the FMR series stops.

    The spliced rent history anchors each metro at its own first ZORI month, so a
    metro whose rent record starts in 2016 cannot be extended backwards without
    extrapolating FMR past its last vintage. Excluding them is correct, and
    naming the cause keeps it from reading as a broken join.
    """
    panel = ingest.regular_panel()
    with_rent = panel.dropna(subset=["median_rent"])
    first = with_rent.groupby("metro")["date"].min()
    return set(first[first > pd.Timestamp("2015-06-30")].index)


def _record_starts_after(frame: pd.DataFrame, date: str) -> set[str]:
    """Metros whose usable record in ``frame`` begins after ``date``.

    A cohort bought at ``date`` cannot contain them. Before the cohort loops
    required the purchase month to be observed, these metros were silently
    simulated from their first available month instead (North Port joined the
    2006 crash cohort as a 2011 purchase), so they never showed up as absent.
    Now they are absent, and this names why.
    """
    first = frame.groupby("metro")["date"].min()
    return set(first[first > pd.Timestamp(date)].index)


def _no_acs_in_link_year() -> set[str]:
    """Metros whose CBSA has no ACS 1-year estimate in 2009.

    Track 12 chain-links FMR and QCEW to ACS growth at 2009, and 1-year estimates
    exist only for areas above 65,000 people, so a metro with no 2009 row cannot
    be linked. That is a property of the survey, not a broken join.
    """
    acs = ingest.acs_annual()
    have = set(acs.loc[acs["year"] == 2009].dropna()["cbsa"])
    xw = ingest.crosswalk()
    return set(xw.loc[~xw["cbsa"].isin(have), "metro"])


def top_metros(top_n: int = 100) -> pd.DataFrame:
    panel = ingest.regular_panel()
    return (
        panel[["region_id", "metro", "size_rank"]]
        .drop_duplicates("region_id")
        .nsmallest(top_n, "size_rank")
    )


def classify(
    name: str,
    present: set[str],
    *,
    top_n: int = 100,
    needs_price: bool = True,
    needs_rent: bool = False,
    needs_cbsa: bool = False,
    min_history_metros: set[str] | None = None,
) -> FrameCoverage:
    """Attribute each large metro's absence from ``present`` to a cause."""
    top = top_metros(top_n)
    expected = set(top["metro"])
    gaps = _upstream_gaps()
    reachable = _cbsa_reachable()

    absences: dict[str, list[str]] = {
        "no_price_upstream": [],
        "no_rent_upstream": [],
        "failed_cbsa_join": [],
        "insufficient_history": [],
        "unexplained": [],
    }
    for metro in sorted(expected - present, key=lambda m: top.set_index("metro").loc[m, "size_rank"]):
        if needs_price and metro in gaps["no_price_upstream"]:
            absences["no_price_upstream"].append(metro)
        elif needs_rent and metro in gaps["no_rent_upstream"]:
            absences["no_rent_upstream"].append(metro)
        elif needs_cbsa and metro not in reachable:
            absences["failed_cbsa_join"].append(metro)
        elif min_history_metros is not None and metro in min_history_metros:
            absences["insufficient_history"].append(metro)
        else:
            absences["unexplained"].append(metro)

    n_present = len(expected & present)
    return FrameCoverage(
        name=name,
        n_present=n_present,
        top_n=top_n,
        covered=n_present / top_n if top_n else 0.0,
        absences={k: v for k, v in absences.items() if v},
    )


def audit(top_n: int = 100) -> list[FrameCoverage]:
    """Coverage of every analysis frame, with absences attributed."""
    from .tracks import t02_rent_vs_buy as t02
    from .tracks import t03_stretch_reversion as t03
    from .tracks import t04_t05_supply as t45
    from .tracks import t06_owner_returns as t06
    from .tracks import t08_crash_cohorts as t08
    from .tracks import t09_affordability as t09
    from .tracks import t10_price_to_wage as t10
    from .tracks import t12_second_series as t12

    no_acs_2009 = _no_acs_in_link_year()
    # ZORI starting after June 2015 rules a metro out of every 2015 cohort, which
    # is the same set that cannot be spliced onto FMR.
    late_zori = _rent_starts_after_fmr_ends()
    late_2006 = _record_starts_after(t08._price_rent_frame(), "2006-06-30")
    checks = [
        classify(
            "track2 cohort 2015",
            set(t02.cohort_outcomes()["metro"]),
            top_n=top_n,
            needs_rent=True,
            min_history_metros=late_zori,
        ),
        classify("track3 observations", set(t03.build_observations()["metro"]), top_n=top_n),
        classify("track4/5 annual", set(t45.annual_metro_frame()["metro"]), top_n=top_n, needs_cbsa=True),
        classify(
            "track6 returns",
            set(t06.metro_returns()["metro"]),
            top_n=top_n,
            needs_rent=True,
            min_history_metros=late_zori,
        ),
        classify(
            "track8 cohort 2006",
            set(t08.cohort_outcomes("2006-06-30")["metro"]),
            top_n=top_n,
            needs_rent=True,
            needs_cbsa=True,
            min_history_metros=_rent_starts_after_fmr_ends() | late_2006,
        ),
        classify("track9 wage panel", set(t09.wage_panel()["metro"]), top_n=top_n, needs_cbsa=True),
        classify("track10 ptw panel", set(t10.price_to_wage_panel()["metro"]), top_n=top_n, needs_cbsa=True),
        classify(
            "track12 ACS-shaped 2006",
            set(t08.cohort_outcomes("2006-06-30", rent_series=t12.acs_shaped_rent_series())["metro"]),
            top_n=top_n,
            needs_rent=True,
            needs_cbsa=True,
            min_history_metros=_rent_starts_after_fmr_ends() | late_2006 | no_acs_2009,
        ),
        classify(
            "track12 income panel",
            set(t12.denominator_panel()["metro"]),
            top_n=top_n,
            needs_cbsa=True,
            min_history_metros=no_acs_2009,
        ),
    ]
    return checks


def report(top_n: int = 100) -> str:
    checks = audit(top_n)
    head = f"coverage audit: which of the top {top_n} metros each analysis reaches"
    lines = [head, "=" * len(head)]
    lines.extend(check.line() for check in checks)

    broken = {c.name: c.unexplained + c.absences.get("failed_cbsa_join", []) for c in checks}
    broken = {k: v for k, v in broken.items() if v}
    if broken:
        lines.append("")
        lines.append("Absences with no legitimate explanation:")
        for name, metros in broken.items():
            lines.append(f"  {name}: {', '.join(metros[:8])}")
    else:
        lines.append("")
        lines.append("Every absence is explained by an upstream gap or a window requirement.")
    return "\n".join(lines)


if __name__ == "__main__":  # pragma: no cover
    print(report())
