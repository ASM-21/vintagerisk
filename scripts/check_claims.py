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
    ("track2_rent_vs_buy.json", "heuristic.n_metros", 171, 0, "171 metros in the 2015 cohort"),
    ("track2_rent_vs_buy.json", "heuristic.spearman_rho", -0.620, 0.01, "rho = -0.62"),
    ("track2_rent_vs_buy.json", "heuristic.overall_win_rate", 0.988, 0.005, "98.8% of metros"),
    ("track2_rent_vs_buy.json", "heuristic.win_rate_below", 1.0, 0.01, "100% below 15x"),
    ("track2_rent_vs_buy.json", "heuristic.win_rate_at_or_above", 0.974, 0.01, "97.4% at or above 15x"),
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
        0.712,
        0.01,
        "permit elasticity 0.71",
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
        0.190,
        0.005,
        "levered owner equity 19.0%",
    ),
    (
        "track6_owner_returns.json",
        "share_metros_beating_6040_unlevered",
        0.737,
        0.01,
        "73.7% of metros beat 60/40 unlevered",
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
        0.043,
        0.005,
        "4.3% win rate for 2006 buyers",
    ),
    (
        "track8_crash_cohorts.json",
        "rule_protection_2006.win_rate_below",
        0.467,
        0.01,
        "47% win rate below 15x in 2006",
    ),
    (
        "track8_crash_cohorts.json",
        "rule_protection_2006.win_rate_at_or_above",
        0.0,
        0.0,
        "no 2006 buyer at or above 15x won",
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
        0.458,
        0.01,
        "46-point discrimination gap in crashes",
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
    # Corrections made alongside track 12 (late-start cohort guard, CBSA map).
    ("track2_rent_vs_buy.json", "heuristic.median_breakeven_month", 20.0, 0.5, "20 months to breakeven"),
    ("track6_owner_returns.json", "n_metros", 171, 0, "171 metros in track 6"),
    ("track8_crash_cohorts.json", "crash_cohorts.[cohort=2006-06].n_metros", 164, 0, "164 metros in 2006"),
    (
        "track8_crash_cohorts.json",
        "rule_protection_2006.median_advantage_below",
        -0.075,
        0.005,
        "median below-15x 2006 buyer finished 7.5% behind",
    ),
    ("track8_crash_cohorts.json", "rule_protection_2006.drawdown_rho", -0.714, 0.01, "drawdown rho -0.71"),
    ("track8_crash_cohorts.json", "crash_cohorts.[cohort=2006-06].metros_ever_underwater", 70, 0, "70 of 164 underwater"),
    ("synthesis.json", "rule_stability_range", 0.083, 0.005, "rule rho range 0.08"),
    ("synthesis.json", "metro_identity_rho_2022_vs_2015", 0.256, 0.005, "2022 vs 2015 ordering 0.26"),
    ("synthesis.json", "era_splits.track4_permit_elasticity.2015-2019.beta", 0.214, 0.01, "2015-2019 elasticity 0.21"),
    ("synthesis.json", "era_splits.track4_permit_elasticity.2020-2023.beta", 0.472, 0.01, "2020-2023 elasticity 0.47"),
    ("holdout.json", "within_year_decay.attenuation_factor", 3.98, 0.05, "slope attenuates 4.0x"),
    ("track9_affordability.json", "post_2021_bracket.breakeven_wage_growth_vs_peak", 0.048, 0.001, "4.8% breakeven wage growth"),
    ("track9_affordability.json", "least_affordable.ratio_2006", 0.294, 0.001, "2006 peak ratio 0.294"),
    ("track10_price_to_wage.json", "denominator_check.rows.[horizon_years=5].r2_price_only", 0.351, 0.002, "price-only R² 0.351"),
    ("track10_price_to_wage.json", "denominator_invariance.growth_drift_shift", 0.025, 0.002, "growth drift moves beta 0.025"),
    # Track 12: a second rent series and a second income series.
    ("track12_second_series.json", "acs_coverage.n_cbsa", 584, 0, "584 CBSAs in ACS 1-year"),
    ("track12_second_series.json", "acs_vs_zori.cumulative_growth_corr", 0.593, 0.005, "ACS vs ZORI cumulative 0.59"),
    ("track12_second_series.json", "acs_vs_zori.annual_within_year_corr", 0.199, 0.005, "ACS vs ZORI annual 0.20"),
    ("track12_second_series.json", "fmr_vs_acs.contemporaneous_annual_corr", -0.045, 0.005, "same-year FMR vs ACS -0.04"),
    ("track12_second_series.json", "fmr_vs_acs.best_lag_years", 3, 0, "FMR lags ACS by three years"),
    ("track12_second_series.json", "fmr_vs_acs.best_lag_corr", 0.318, 0.005, "lag-3 correlation 0.32"),
    ("track12_second_series.json", "fmr_vs_acs.cumulative_growth_corr", 0.341, 0.005, "cumulative FMR vs ACS 0.34"),
    ("track12_second_series.json", "fmr_vs_acs.acs_minus_fmr_growth.mean", 0.0041, 0.0005, "FMR 0.41pp/yr slower"),
    ("track12_second_series.json", "fmr_vs_acs.acs_minus_fmr_growth.sd", 0.0137, 0.0005, "gap sd 1.37pp"),
    ("track12_second_series.json", "fmr_vs_acs.acs_minus_fmr_growth.share_beyond_2pp", 0.149, 0.005, "14.9% beyond 2pp"),
    ("track12_second_series.json", "placebo.annual_at_best_lag.null_p975", 0.060, 0.02, "placebo p97.5 0.06"),
    ("track12_second_series.json", "placebo.annual_at_best_lag.p_value", 0.002, 0.001, "placebo p = 0.002"),
    ("track12_second_series.json", "track8_rerun.max_win_rate_shift", 0.024, 0.003, "win rates move at most 2.4 points"),
    ("track12_second_series.json", "track8_rerun.max_rho_shift", 0.050, 0.005, "rho moves at most 0.05"),
    ("track12_second_series.json", "track8_rerun.any_majority_flip", False, None, "no majority flip"),
    ("track12_second_series.json", "track8_rerun.rule_still_discriminates_everywhere", True, None, "rule discriminates everywhere"),
    (
        "track12_second_series.json",
        "track8_metro_specific_stress.metro_specific_correction.owner_win_rate",
        0.030,
        0.003,
        "2006 win rate 3.0% under metro-specific extrapolation",
    ),
    ("track12_second_series.json", "income_growth_gap.qcew_grew_faster_pre_pandemic", False, None, "ACS income grew faster 2009-2019"),
    ("track12_second_series.json", "income_growth_gap.windows.0.mean_acs_income_growth", 0.0251, 0.0005, "ACS income 2.51%/yr"),
    ("track12_second_series.json", "income_growth_gap.windows.0.mean_qcew_growth", 0.0230, 0.0005, "QCEW pay 2.30%/yr"),
    ("track12_second_series.json", "income_growth_gap.metro_gap_sd_pre_pandemic", 0.0073, 0.0005, "gap sd 0.73pp"),
    ("track12_second_series.json", "denominator_swap.max_beta_shift", 0.003, 0.001, "slope moves at most 0.003"),
    ("track12_second_series.json", "denominator_swap.null_survives", True, None, "track 10 null survives"),
    ("track12_second_series.json", "swap_power_check.real_swap_shift", 0.0007, 0.0003, "real swap moves slope 0.0007"),
    ("track12_second_series.json", "swap_power_check.scrambled_shift_median", 0.0069, 0.001, "scrambled median 0.0069"),
    ("track12_second_series.json", "swap_power_check.share_scrambled_moving_more", 1.0, 0.0, "every scramble moves more"),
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
