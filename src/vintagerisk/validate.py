"""Track 1 validation: does the assembled panel actually describe US housing?

Each check returns a :class:`Check` with a name, a pass/fail, and the number it
turned on, so the report doubles as a set of pinned facts. Tests in
``tests/test_panel.py`` assert on these numbers directly, which means a silent
change in an upstream parse fails CI rather than propagating into a finding.

The strongest checks here are the ones that use data Zillow did not produce:
Case-Shiller (repeat-sales on recorded deeds) against ZHVI (a model over listings
and assessments) is a real independent comparison, not a self-consistency check.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from . import ingest
from . import property as prop


@dataclass
class Check:
    name: str
    passed: bool
    value: float | str
    detail: str = ""
    extra: dict = field(default_factory=dict)

    def line(self) -> str:
        mark = "PASS" if self.passed else "FAIL"
        val = f"{self.value:,.4g}" if isinstance(self.value, (int, float)) else self.value
        return f"[{mark}] {self.name}: {val}" + (f"  ({self.detail})" if self.detail else "")


def _peak_to_trough(panel: pd.DataFrame, metro: str, lo: str, hi: str) -> float:
    series = panel[(panel["metro"] == metro)].set_index("date")["median_price"]
    window = series.loc[lo:hi].dropna()
    if window.empty:
        return np.nan
    return float(window.min() / window.max() - 1.0)


def run_checks() -> list[Check]:
    panel = ingest.metro_panel()
    cov = prop.coverage(panel)
    checks: list[Check] = []

    checks.append(
        Check(
            "panel_rows",
            cov.n_rows > 200_000,
            cov.n_rows,
            f"{cov.n_metros} metros, {cov.start:%Y-%m} to {cov.end:%Y-%m}",
        )
    )
    checks.append(
        Check("price_coverage", cov.fraction("median_price") > 0.99, cov.fraction("median_price"))
    )
    checks.append(
        Check(
            "rent_coverage",
            0.15 < cov.fraction("median_rent") < 0.30,
            cov.fraction("median_rent"),
            "ZORI starts 2015 and covers fewer metros, so low is expected",
        )
    )

    # Interior gaps. Zillow drops a month when it cannot estimate one, and that
    # happens even in large metros (Dallas is missing 2004-03). So gaps are a
    # real property of the data, not a parse bug, and the contiguity assumption
    # every month-over-month calculation wants is simply false. What has to hold
    # is that the gaps are *isolated*: short enough that linear interpolation
    # across them in `regular_panel` is a rounding decision, not a modelling one.
    gaps = ingest.gap_report()
    checks.append(
        Check(
            "max_consecutive_gap_months",
            int(gaps["max_run"]) <= 12,
            int(gaps["max_run"]),
            f"{gaps['gap_months']} gap-months across {gaps['gap_metros']} metros; "
            f"{gaps['share_of_rows']:.3%} of price rows are interpolated",
        )
    )
    checks.append(
        Check(
            "interpolated_share_small",
            gaps["share_of_rows"] < 0.01,
            gaps["share_of_rows"],
            "interpolation must stay a rounding decision, not a modelling one",
        )
    )

    # The 2008-2012 bust has to be visible, and visible where it actually happened.
    busts = {"Las Vegas, NV": -0.55, "Phoenix, AZ": -0.45, "Miami, FL": -0.40}
    for metro, threshold in busts.items():
        drop = _peak_to_trough(panel, metro, "2006-01-01", "2012-12-31")
        checks.append(
            Check(
                f"bust_{metro.split(',')[0].lower().replace(' ', '_')}",
                drop <= threshold,
                drop,
                f"2006-2012 peak-to-trough, expected <= {threshold:.0%}",
            )
        )
    # ...and should be far milder in a metro that did not bubble.
    texas = _peak_to_trough(panel, "Dallas, TX", "2006-01-01", "2012-12-31")
    checks.append(
        Check("bust_dallas_mild", texas > -0.15, texas, "Texas did not have a 2008 price collapse")
    )

    # Independent series: Case-Shiller repeat-sales vs Zillow's hedonic index.
    cs = ingest.case_shiller()
    merged = cs.merge(panel[["metro", "date", "median_price"]], on=["metro", "date"], how="inner")
    corrs = {}
    for metro, grp in merged.groupby("metro"):
        grp = grp.sort_values("date")
        a = grp["cs_index"].pct_change(12).dropna()
        b = grp["median_price"].pct_change(12).dropna()
        idx = a.index.intersection(b.index)
        if len(idx) > 24:
            corrs[metro] = float(np.corrcoef(a.loc[idx], b.loc[idx])[0, 1])
    median_corr = float(np.median(list(corrs.values())))
    worst = min(corrs, key=corrs.get)
    checks.append(
        Check(
            "case_shiller_yoy_corr_median",
            median_corr > 0.90,
            median_corr,
            f"{len(corrs)} metros; worst is {worst} at {corrs[worst]:.3f}",
            extra=corrs,
        )
    )

    # A second Zillow cut (single-family only, different mirror, different vintage)
    # should agree closely with the headline series. This catches mirror mixups.
    sfr = ingest.zillow_long("zhvi_sfr", "sfr_price")
    both = panel.merge(sfr[["region_id", "date", "sfr_price"]], on=["region_id", "date"])
    ratio = (both["sfr_price"] / both["median_price"]).dropna()
    checks.append(
        Check(
            "sfr_vs_headline_median_ratio",
            0.95 < float(ratio.median()) < 1.12,
            float(ratio.median()),
            "single-family-only ZHVI runs slightly above the SFR+condo tier index",
        )
    )

    # Price-to-rent: the folk rule says 15-20x is "normal", so the national
    # distribution should straddle that, not sit at 3x or 90x.
    ptr = prop.price_to_rent(panel).dropna()
    checks.append(
        Check(
            "price_to_rent_median",
            10 < float(ptr.median()) < 30,
            float(ptr.median()),
            f"IQR {ptr.quantile(0.25):.1f}-{ptr.quantile(0.75):.1f}",
        )
    )

    # Macro companions.
    rates = ingest.mortgage_rates()
    checks.append(
        Check(
            "mortgage_rate_range",
            0.02 < rates["mortgage_rate"].min() and rates["mortgage_rate"].max() < 0.09,
            float(rates["mortgage_rate"].min()),
            f"min {rates['mortgage_rate'].min():.2%}, max {rates['mortgage_rate'].max():.2%}, "
            f"{rates['date'].min():%Y-%m} to {rates['date'].max():%Y-%m}",
        )
    )

    perm = ingest.permits()
    national = perm.groupby("year")["total"].sum()
    checks.append(
        Check(
            "permits_national_scale",
            600_000 < national.mean() < 2_000_000,
            float(national.mean()),
            "metro-table sum; national totals ran ~1.0-1.7M units/yr over 2013-2024",
        )
    )

    xw = crosswalk_report()
    checks.append(
        Check(
            "crosswalk_top100",
            xw["top100"] >= 0.95,
            xw["top100"],
            f"overall {xw['overall']:.1%} of {xw['n_metros']} metros matched to a CBSA",
        )
    )
    return checks


def crosswalk_report() -> dict:
    """Coverage of the Zillow-to-CBSA join, by metro size."""
    panel = ingest.metro_panel()
    metros = panel[["region_id", "size_rank"]].drop_duplicates("region_id")
    matched = set(ingest.crosswalk()["region_id"])
    metros = metros.assign(matched=metros["region_id"].isin(matched))
    top100 = metros.nsmallest(100, "size_rank")
    return {
        "n_metros": len(metros),
        "overall": float(metros["matched"].mean()),
        "top100": float(top100["matched"].mean()),
        "top100_missing": top100.loc[~top100["matched"], "region_id"].tolist(),
    }


def report() -> str:
    checks = run_checks()
    n_pass = sum(c.passed for c in checks)
    head = f"track 1 validation: {n_pass}/{len(checks)} checks passed"
    return "\n".join([head, "=" * len(head), *(c.line() for c in checks)])


if __name__ == "__main__":  # pragma: no cover
    print(report())


def fmr_vs_zori() -> dict:
    """How far HUD's administrative rent agrees with market rent, in the one
    year both exist.

    This is the check that decides whether FMR may be used at all, and it is why
    :func:`vintagerisk.ingest.long_rent_series` uses FMR's growth rather than
    its level: the level gap is large AND metro-specific, so a level splice would
    corrupt exactly the cross-metro ranking track 8 tests.
    """
    from scipy import stats as _stats

    fmr = ingest.fmr_metro()
    xw = ingest.crosswalk()[["region_id", "cbsa"]]
    panel = ingest.regular_panel()
    zori = panel[(panel["date"].dt.year == 2015) & (panel["date"].dt.month == 12)]
    merged = (
        zori.dropna(subset=["median_rent"])
        .merge(xw, on="region_id")
        .merge(fmr[fmr["year"] == 2015], on="cbsa")
    )
    ratio = merged["fmr_2br"] / merged["median_rent"]
    return {
        "n_metros": len(merged),
        "level_correlation": float(np.corrcoef(merged["fmr_2br"], merged["median_rent"])[0, 1]),
        "rank_correlation": float(
            _stats.spearmanr(merged["fmr_2br"], merged["median_rent"]).statistic
        ),
        "ratio_median": float(ratio.median()),
        "ratio_p10": float(ratio.quantile(0.10)),
        "ratio_p90": float(ratio.quantile(0.90)),
        "verdict": "growth usable, level not: the ratio varies too much across metros",
    }


def splice_report() -> dict:
    """Verify the FMR-to-ZORI join introduces no level break."""
    series = ingest.long_rent_series()
    jumps = []
    for _, grp in series.groupby("region_id"):
        indexed = grp.sort_values("date").set_index("date")["rent"]
        try:
            jumps.append(indexed.loc["2015-01-31"] / indexed.loc["2014-12-31"] - 1.0)
        except KeyError:  # pragma: no cover
            continue
    arr = np.array(jumps)
    return {
        "n_metros": int(len(arr)),
        "max_abs_jump": float(np.abs(arr).max()),
        "median_jump": float(np.median(arr)),
        "note": "residual is one month of FMR-implied growth, not a level break",
    }


def stretch_vs_price_to_income(snapshot: str = "2019-12-31") -> dict:
    """Does track 3's substitute measure rank metros the way price-to-income does?

    Track 3 could not build price-to-income and replaced it with deviation from
    a metro's own long-run trend, stating at the time that this is a different
    question. With one ACS income cross-section that claim becomes measurable.

    If the two ranked metros similarly, track 3 would be a reasonable stand-in
    for the original design. They do not. Reported here rather than buried,
    because it bounds what track 3's result can be cited for.
    """
    from scipy import stats as _stats

    from .tracks import t03_stretch_reversion as _t03

    acs = ingest.acs_metro()
    xw = ingest.crosswalk()[["metro", "cbsa"]]
    obs = _t03.build_observations()
    snap = obs[obs["date"] == pd.Timestamp(snapshot)][["metro", "stretch", "real_price", "fwd_3y"]]
    merged = snap.merge(xw, on="metro").merge(acs, on="cbsa").dropna(subset=["stretch"])
    merged["price_to_income"] = merged["real_price"] / merged["acs_median_household_income"]

    rho = float(_stats.spearmanr(merged["stretch"], merged["price_to_income"]).statistic)
    pval = float(_stats.spearmanr(merged["stretch"], merged["price_to_income"]).pvalue)

    forward = merged.dropna(subset=["fwd_3y"])
    out = {
        "snapshot": snapshot,
        "n_metros": int(len(merged)),
        "stretch_vs_price_to_income_rho": rho,
        "p_value": pval,
        "price_to_income_median": float(merged["price_to_income"].median()),
        "price_to_income_p10_p90": [
            float(merged["price_to_income"].quantile(0.10)),
            float(merged["price_to_income"].quantile(0.90)),
        ],
        "verdict": (
            "the two measures rank metros nearly independently; track 3 answers a "
            "question about trend deviation and should not be cited as evidence "
            "about price-to-income"
        ),
    }
    if len(forward) > 50:
        out["n_forward"] = int(len(forward))
        out["fwd3y_vs_stretch_rho"] = float(
            _stats.spearmanr(forward["stretch"], forward["fwd_3y"]).statistic
        )
        out["fwd3y_vs_price_to_income_rho"] = float(
            _stats.spearmanr(forward["price_to_income"], forward["fwd_3y"]).statistic
        )
        out["forward_caveat"] = (
            "one calendar date only, so this is a single draw from one macro "
            "period; no inference, descriptive only"
        )
    return out


def acs_vs_zori(year: int = 2019) -> dict:
    """A third rent series, checked against ZORI cross-sectionally."""
    from scipy import stats as _stats

    acs = ingest.acs_metro()
    xw = ingest.crosswalk()[["region_id", "cbsa"]]
    panel = ingest.regular_panel()
    snap = panel[(panel["date"].dt.year == year) & (panel["date"].dt.month == 12)]
    merged = (
        snap.dropna(subset=["median_rent"]).merge(xw, on="region_id").merge(acs, on="cbsa")
    )
    ratio = merged["acs_median_gross_rent"] / merged["median_rent"]
    return {
        "year": year,
        "n_metros": int(len(merged)),
        "rank_correlation": float(
            _stats.spearmanr(merged["acs_median_gross_rent"], merged["median_rent"]).statistic
        ),
        "ratio_median": float(ratio.median()),
        "note": "ACS gross rent includes utilities and covers sitting tenants; "
        "ZORI is asking rent. Close levels here are partly coincidence.",
    }
