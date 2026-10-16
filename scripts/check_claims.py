"""Verify that every number quoted in the prose still matches ``results/``.

Prose drifts. Someone reruns a track, a coefficient moves in the third decimal,
and README.md keeps quoting last week's value forever. This script makes that a
build failure.

Each claim names a file, a dotted path into it, the value the prose asserts, and
a tolerance. Run it after every build::

    python scripts/check_claims.py
"""

from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results"
DOCS = [ROOT / "README.md", ROOT / "FINDINGS.md"]


def _dig(payload, path: str):
    """Walk a dotted path. Integer segments index lists; ``[k=v]`` selects."""
    node = payload
    for part in path.split("."):
        match = re.fullmatch(r"\[(\w+)=([^\]]+)\]", part)
        if match:
            key, want = match.groups()
            node = next(
                item for item in node if str(item.get(key)) == want
            )
        elif part.isdigit():
            node = node[int(part)]
        else:
            node = node[part]
    return node


#: (results file, dotted path, expected value, tolerance, where the prose says it)
CLAIMS = [
    ("track1_validation.json", "n_passed", 15, 0, "15 of 15 validation checks"),
    ("track1_validation.json", "n_checks", 15, 0, "15 of 15 validation checks"),
    ("track1_validation.json", "crosswalk.top100", 1.0, 0.0, "all top-100 metros crosswalked"),
    ("track2_rent_vs_buy.json", "heuristic.n_metros", 185, 0, "185 metros in the 2015 cohort"),
    ("track2_rent_vs_buy.json", "heuristic.spearman_rho", -0.607, 0.01, "rho = -0.61"),
    ("track2_rent_vs_buy.json", "heuristic.overall_win_rate", 0.984, 0.01, "98% of metros"),
    ("track2_rent_vs_buy.json", "heuristic.win_rate_below", 1.0, 0.01, "100% below 15x"),
    ("track2_rent_vs_buy.json", "heuristic.win_rate_at_or_above", 0.964, 0.01, "96% at or above 15x"),
    (
        "track2_rent_vs_buy.json",
        "start_grid.[start=2022-06-30].overall_win_rate",
        0.149,
        0.02,
        "15% for the 2022 cohort",
    ),
    (
        "track3_stretch_reversion.json",
        "horizons.[horizon_years=3].beta_per_sigma",
        0.0377,
        0.004,
        "3-year beta +0.038",
    ),
    (
        "track3_stretch_reversion.json",
        "horizons.[horizon_years=10].beta_per_sigma",
        -0.0605,
        0.006,
        "10-year beta -0.061",
    ),
    (
        "track3_stretch_reversion.json",
        "horizons.[horizon_years=3].r_squared",
        0.015,
        0.005,
        "R-squared 1.5%",
    ),
    (
        "track45_supply.json",
        "track4.overall.beta.price_growth_lag1",
        0.718,
        0.06,
        "permit elasticity 0.72",
    ),
    (
        "track45_supply.json",
        "track5.with_demand_control.beta.log_permits_lag1",
        -0.005,
        0.005,
        "rent effect -0.3pp, not distinguishable from zero",
    ),
    ("track6_owner_returns.json", "benchmark_6040_cagr", 0.098, 0.005, "60/40 returned 9.8%"),
    (
        "track6_owner_returns.json",
        "median_unlevered_cagr",
        0.109,
        0.008,
        "unlevered housing 10.9%",
    ),
    (
        "track6_owner_returns.json",
        "median_levered_equity_cagr",
        0.188,
        0.01,
        "levered owner equity 18.8%",
    ),
    (
        "track6_owner_returns.json",
        "share_metros_beating_6040_unlevered",
        0.724,
        0.03,
        "72% of metros beat 60/40 unlevered",
    ),
    (
        "track7_falsification.json",
        "independent_price_series.diagnosis",
        "era, not measurement",
        None,
        "Case-Shiller disagreement is about era",
    ),
    (
        "track7_falsification.json",
        "disagreement_decomposition.attribution.dominant",
        "era",
        None,
        "era term dominates",
    ),
    ("track7_falsification.json", "placebo.passes", True, None, "placebo collapses"),
    (
        "track7_falsification.json",
        "effective_sample.rows.[horizon_years=5].independent_metro_windows",
        373,
        20,
        "373 independent 5-year windows",
    ),
    (
        "track9_affordability.json",
        "episodes.[episode=full_2003_2023].median_price_share",
        0.822,
        0.03,
        "82% of the 20-year payment rise is price",
    ),
    (
        "track9_affordability.json",
        "episodes.[episode=tightening_2021_2023].median_rate_effect",
        503.5,
        20.0,
        "$504/mo rate effect in 2021-2023",
    ),
    (
        "track9_affordability.json",
        "episodes.[episode=tightening_2021_2023].metros_where_rate_dominates",
        195,
        0,
        "rate dominates in all 195 metros",
    ),
    (
        "track9_affordability.json",
        "episodes.[episode=zirp_2011_2021].median_rate_effect",
        -137.7,
        10.0,
        "falling rates offset $138/mo in the 2010s",
    ),
    (
        "track10_price_to_wage.json",
        "denominator_check.max_r2_gain_from_wages",
        0.025,
        0.02,
        "wage denominator adds ~0.02 R-squared",
    ),
    (
        "track10_price_to_wage.json",
        "lookahead_check.rows.[horizon_years=3].beta_inflation",
        1.54,
        0.1,
        "full-sample FE inflates beta 54% at 3 years",
    ),
    (
        "track10_price_to_wage.json",
        "headline_expanding_window.[horizon_years=5].beta_per_log_point",
        -0.217,
        0.03,
        "expanding-window beta -0.22 at 5 years",
    ),
    (
        "track9_affordability.json",
        "least_affordable.worst_year_by_ratio",
        2006,
        0,
        "payment-to-wage peaked in 2006",
    ),
    (
        "track9_affordability.json",
        "post_2021_bracket.breakeven_wage_growth_vs_peak",
        0.057,
        0.01,
        "2023 matches the peak only at 5.7% wage growth",
    ),
    (
        "track10_price_to_wage.json",
        "denominator_invariance.level_rescale_shift",
        0.0,
        1e-9,
        "null is exactly invariant to denominator level",
    ),
    (
        "track45_supply.json",
        "track4_coverage.metros_recovered",
        70,
        5,
        "70 metros recovered from the incomplete population file",
    ),
    (
        "track7_falsification.json",
        "panel_composition.entry_timing_gap",
        0.122,
        0.02,
        "entry-timing gap 0.122",
    ),
    (
        "track7_falsification.json",
        "panel_composition.size_gap",
        0.043,
        0.02,
        "size gap 0.043",
    ),
    (
        "track7_falsification.json",
        "summary.verdicts_robust_to_composition",
        False,
        None,
        "3-year momentum is not robust to composition",
    ),
    (
        "synthesis.json",
        "era_splits.track3_stretch_3y_balanced.2015-2021.beta",
        0.088,
        0.015,
        "balanced 2015-2021 beta +0.088",
    ),
    (
        "track45_supply.json",
        "composition.track5.balanced.beta",
        -0.0072,
        0.003,
        "track 5 balanced coefficient -0.0072",
    ),
    (
        "track45_supply.json",
        "composition.track5_null_robust",
        False,
        None,
        "track 5's null is not robust to composition",
    ),
    (
        "track45_supply.json",
        "composition.track4_sign_robust",
        True,
        None,
        "track 4 sign is robust to composition",
    ),
    (
        "specification_curves.json",
        "track10_reversion_5y.share_significant_and_same_sign",
        1.0,
        0.0,
        "track 10 holds in 36 of 36 specifications",
    ),
    (
        "specification_curves.json",
        "track3_reversion_10y.conditional_on_justified_measure.share_significant_and_same_sign",
        1.0,
        0.0,
        "track 3 holds in 18 of 18 on the justified measure",
    ),
    (
        "specification_curves.json",
        "track3_reversion_10y.influence.most_influential",
        "measure",
        None,
        "measure is the dominant analyst choice",
    ),
    (
        "track1_validation.json",
        "lever_audit.0.ok",
        True,
        None,
        "every audited parameter is connected",
    ),
    (
        "holdout.json",
        "n_findings_with_cross_sectional_skill",
        0,
        0,
        "zero findings show out-of-sample ordering skill",
    ),
    (
        "holdout.json",
        "track10.median_r2_within_year",
        -0.672,
        0.05,
        "track 10 within-year OOS R-squared -0.67",
    ),
    (
        "holdout.json",
        "within_year_decay.attenuation_factor",
        3.93,
        0.3,
        "within-year signal attenuates 3.9x",
    ),
    (
        "holdout.json",
        "within_year_decay.signal_inverted",
        False,
        None,
        "the signal decays rather than reversing",
    ),
    (
        "track11_international.json",
        "era_split_10y.pre_1950.beta",
        -0.0775,
        0.01,
        "pre-1950 international reversion -0.078",
    ),
    (
        "track11_international.json",
        "era_split_10y.post_1950.beta",
        0.0117,
        0.01,
        "post-1950 international reversion +0.012",
    ),
    (
        "track11_international.json",
        "price_to_rent_history.median",
        20.28,
        0.5,
        "historical median price-to-rent 20.3",
    ),
    (
        "track11_international.json",
        "price_to_rent_history.share_below_15x_since_2000",
        0.0039,
        0.005,
        "0.4% of country-years below 15x since 2000",
    ),
    ("synthesis.json", "rule_stability_range", 0.096, 0.02, "rule rho range 0.10"),
    (
        "synthesis.json",
        "metro_identity_rho_2022_vs_2015",
        0.271,
        0.03,
        "2022 ordering correlates 0.27 with 2015",
    ),
    (
        "synthesis.json",
        "level_spreads.housing_minus_benchmark.sign_flips",
        True,
        None,
        "housing vs 60/40 flips sign across cohorts",
    ),
    (
        "synthesis.json",
        "era_splits.track3_spread.sign_flips",
        True,
        None,
        "track 3 stretch beta flips sign by era",
    ),
    (
        "synthesis.json",
        "track4_full_window_exceeds_both_subperiods",
        True,
        None,
        "track 4 pooled estimate exceeds both subperiods",
    ),
    (
        "track8_crash_cohorts.json",
        "crash_cohorts.[cohort=2006-06].owner_win_rate",
        0.081,
        0.02,
        "8% win rate for 2006 buyers",
    ),
    (
        "track8_crash_cohorts.json",
        "rule_protection_2006.win_rate_below",
        0.571,
        0.05,
        "57% win rate below 15x in 2006",
    ),
    (
        "track8_crash_cohorts.json",
        "rule_protection_2006.win_rate_at_or_above",
        0.0072,
        0.01,
        "0.7% win rate at or above 15x in 2006",
    ),
    (
        "track8_crash_cohorts.json",
        "stress_flips_conclusion",
        False,
        None,
        "FMR growth stress does not flip the conclusion",
    ),
    (
        "synthesis.json",
        "discrimination_gap_crash_mean",
        0.510,
        0.03,
        "51% discrimination gap in crashes",
    ),
    (
        "synthesis.json",
        "discrimination_gap_boom_mean",
        0.133,
        0.03,
        "13% discrimination gap in booms",
    ),
    (
        "track45_supply.json",
        "track4_zoning.proxy_vs_wrluri_rho",
        0.042,
        0.04,
        "permits proxy vs WRLURI rho is ~zero",
    ),
    (
        "track1_validation.json",
        "stretch_vs_price_to_income.stretch_vs_price_to_income_rho",
        0.183,
        0.03,
        "track 3 substitute correlates 0.18 with price-to-income",
    ),
    (
        "track1_validation.json",
        "acs_vs_zori.rank_correlation",
        0.892,
        0.03,
        "ACS gross rent ranks metros like ZORI",
    ),
    (
        "track1_validation.json",
        "fmr_vs_zori.ratio_median",
        0.843,
        0.02,
        "FMR runs 16% below ZORI",
    ),
    (
        "synthesis.json",
        "levels.[cohort=2019-06].housing_minus_benchmark",
        -0.0043,
        0.003,
        "2019 cohort: housing lost to 60/40",
    ),
]


def main() -> int:
    if not RESULTS.exists():
        print("results/ missing; run scripts/build_all.py first")
        return 2

    failures = []
    cache: dict[str, dict] = {}
    for filename, path, expected, tol, where in CLAIMS:
        payload = cache.setdefault(filename, json.loads((RESULTS / filename).read_text()))
        try:
            actual = _dig(payload, path)
        except (KeyError, IndexError, StopIteration, TypeError) as exc:
            failures.append(f"{filename}:{path} not found ({exc.__class__.__name__}) [{where}]")
            continue
        if tol is None:
            ok = actual == expected
        else:
            ok = abs(float(actual) - float(expected)) <= tol
        if not ok:
            failures.append(
                f"{filename}:{path} = {actual!r}, prose claims {expected!r} "
                f"(tol {tol}) [{where}]"
            )

    print(f"checked {len(CLAIMS)} claims against {len(cache)} result files")
    for line in failures:
        print(f"  MISMATCH {line}")
    if failures:
        print(f"\n{len(failures)} claim(s) out of date. Update the prose or the analysis.")
        return 1
    print("all claims match the current results")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
