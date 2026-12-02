"""Every headline number, pinned. These fail on drift, which is the point.

If a rerun moves any of these, either the data changed or a method changed. Both
require updating FINDINGS.md, which ``scripts/check_claims.py`` then enforces.
"""

import json
import sys
from pathlib import Path

import pytest
from conftest import needs_data, needs_results

from vintagerisk import ingest, validate
from vintagerisk.tracks import t02_rent_vs_buy as t02
from vintagerisk.tracks import t03_stretch_reversion as t03
from vintagerisk.tracks import t06_owner_returns as t06
from vintagerisk.tracks import t09_affordability as t09

RESULTS = Path(__file__).resolve().parents[1] / "results"


def _load(name):
    return json.loads((RESULTS / name).read_text())


# ------------------------------------------------------------------ track 2


@needs_data
def test_t2_heuristic_ranks_but_does_not_decide():
    outcomes = t02.cohort_outcomes()
    stats = t02.heuristic_test(outcomes)
    assert stats["n_metros"] == 171
    # The rule ranks well...
    assert stats["spearman_rho"] == pytest.approx(-0.620, abs=0.01)
    # ...but barely separates winners from losers, because nearly everyone won.
    assert stats["win_rate_below"] == pytest.approx(1.00, abs=0.01)
    assert stats["win_rate_at_or_above"] == pytest.approx(0.974, abs=0.01)
    assert stats["overall_win_rate"] > 0.98


@needs_data
def test_t2_win_rate_collapses_for_the_2022_cohort():
    """The 2015 result is a regime, not a law. This is the number that shows it."""
    grid = t02.start_date_grid().set_index("start")
    assert grid.loc["2015-06-30", "overall_win_rate"] == pytest.approx(0.988, abs=0.01)
    assert grid.loc["2022-06-30", "overall_win_rate"] == pytest.approx(0.149, abs=0.02)
    assert grid.loc["2022-06-30", "median_advantage_pct"] < 0


@needs_data
def test_t2_rank_correlation_survives_every_assumption_change():
    sens = t02.sensitivity()
    assert (sens["spearman_rho"] < -0.5).all()
    # But the win rate does move, most under an all-cash purchase.
    assert sens.set_index("variant").loc["down_100pct_cash", "overall_win_rate"] < 0.95


# ------------------------------------------------------------------ track 3


@needs_results
def test_t3_horizon_pattern_is_momentum_then_reversion():
    payload = _load("track3_stretch_reversion.json")
    by_h = {r["horizon_years"]: r for r in payload["horizons"]}
    assert by_h[3]["beta_per_sigma"] == pytest.approx(0.0377, abs=0.004)
    assert by_h[3]["beta_ci_low"] > 0  # momentum at 3 years
    assert by_h[5]["beta_ci_low"] < 0 < by_h[5]["beta_ci_high"]  # nothing at 5
    assert by_h[10]["beta_ci_high"] < 0  # reversion at 10


@needs_results
def test_t3_naive_standard_errors_would_have_been_badly_wrong():
    payload = _load("track3_stretch_reversion.json")
    for row in payload["horizons"]:
        assert row["se_understatement_factor"] > 3.0


@needs_results
def test_t3_explains_almost_none_of_the_variance():
    """The coefficients are signed and stable; they are also nearly useless."""
    payload = _load("track3_stretch_reversion.json")
    for row in payload["horizons"]:
        assert row["r_squared"] < 0.11


@needs_data
def test_t3_sigma_scaling_is_more_contaminated_by_sample_age():
    """The reason the headline uses the raw log gap rather than the sigma version."""
    artifact = t03.sigma_scaling_artifact(t03.build_observations())
    raw = abs(artifact["stretch"]["corr_magnitude_with_history"])
    sigma = abs(artifact["stretch_sigma"]["corr_magnitude_with_history"])
    assert sigma > raw
    assert artifact["contamination_ratio"] == pytest.approx(1.81, abs=0.05)


@needs_data
def test_t3_dispersion_ratio_does_not_discriminate():
    """Pinned so the discarded diagnostic is not re-derived as evidence."""
    artifact = t03.sigma_scaling_artifact(t03.build_observations())
    raw = artifact["stretch"]["dispersion_ratio_early_over_late"]
    sigma = artifact["stretch_sigma"]["dispersion_ratio_early_over_late"]
    assert abs(sigma - raw) < 0.1


# ------------------------------------------------------------------ tracks 4/5


@needs_results
def test_t4_permits_respond_to_prices_and_more_so_where_supply_is_elastic():
    payload = _load("track45_supply.json")["track4"]
    beta = payload["overall"]["beta"]["price_growth_lag1"]
    assert beta == pytest.approx(0.718, abs=0.08)
    assert payload["overall"]["ci_low"]["price_growth_lag1"] > 0
    groups = payload["by_supply_group"]
    assert (
        groups["high_supply"]["beta"]["price_growth_lag1"]
        > groups["low_supply"]["beta"]["price_growth_lag1"]
    )
    # The constrained group's response is not distinguishable from zero.
    assert groups["low_supply"]["ci_low"]["price_growth_lag1"] < 0


@needs_results
def test_t5_permitting_effect_on_rents_is_indistinguishable_from_zero():
    payload = _load("track45_supply.json")["track5"]
    controlled = payload["with_demand_control"]
    beta = controlled["beta"]["log_permits_lag1"]
    assert beta == pytest.approx(-0.005, abs=0.005)
    assert controlled["ci_low"]["log_permits_lag1"] < 0 < controlled["ci_high"]["log_permits_lag1"]
    assert controlled["within_r_squared"] < 0.02


# ------------------------------------------------------------------ track 6


@needs_data
def test_t6_leverage_not_housing_is_what_beat_the_benchmark():
    payload = t06.run()
    assert payload["benchmark_6040_cagr"] == pytest.approx(0.098, abs=0.005)
    assert payload["median_unlevered_cagr"] == pytest.approx(0.109, abs=0.008)
    assert payload["median_levered_equity_cagr"] == pytest.approx(0.188, abs=0.01)
    # Unlevered housing barely beat 60/40; levered equity nearly always did.
    assert 0.6 < payload["share_metros_beating_6040_unlevered"] < 0.85
    assert payload["share_metros_beating_6040_levered"] > 0.95


@needs_data
def test_t6_measured_housing_volatility_is_implausibly_low():
    """Pinned precisely because it must not be read as a real risk estimate."""
    payload = t06.run()
    assert payload["median_unlevered_vol"] < 0.03
    assert payload["benchmark_6040_vol"] > 4 * payload["median_unlevered_vol"]


# ------------------------------------------------------------------ track 7


@needs_results
def test_t7_case_shiller_disagreement_is_about_era_not_measurement():
    payload = _load("track7_falsification.json")["independent_price_series"]
    assert payload["raw_signs_agree"] is False
    assert payload["matched_signs_agree"] is True
    assert payload["diagnosis"] == "era, not measurement"


@needs_results
def test_t7_disagreement_decomposes_to_the_era_term():
    attribution = _load("track7_falsification.json")["disagreement_decomposition"]["attribution"]
    assert attribution["dominant"] == "era"
    assert abs(attribution["era_effect"]) > 10 * abs(attribution["metro_set_effect"])


@needs_results
def test_t7_placebo_collapses():
    placebo = _load("track7_falsification.json")["placebo"]
    assert placebo["passes"] is True
    assert abs(placebo["placebo_mean"]) < 0.002
    assert placebo["real_over_placebo_sd"] > 10


@needs_results
def test_t7_verdicts_survive_reclustering():
    assert _load("track7_falsification.json")["block_structure"]["all_verdicts_unchanged"] is True


@needs_results
def test_t7_effective_sample_is_two_orders_smaller_than_the_row_count():
    rows = _load("track7_falsification.json")["effective_sample"]["rows"]
    by_h = {r["horizon_years"]: r for r in rows}
    assert by_h[5]["independent_metro_windows"] < 500
    assert by_h[5]["overstatement_ratio"] > 50


@needs_results
def test_t7_independent_price_cut_reproduces_track2():
    payload = _load("track7_falsification.json")["independent_price_cut"]
    assert abs(payload["rho_difference"]) < 0.12
    assert abs(payload["win_rate_difference"]) < 0.05


# ---------------------------------------------------------------- synthesis


@needs_results
def test_synthesis_every_level_statistic_is_regime_dependent():
    spreads = _load("synthesis.json")["level_spreads"]
    assert len(spreads) == 4
    for name, spread in spreads.items():
        assert spread["verdict"].startswith("REGIME"), f"{name} unexpectedly stable"


@needs_results
def test_synthesis_two_level_statistics_flip_sign():
    spreads = _load("synthesis.json")["level_spreads"]
    flipped = [k for k, v in spreads.items() if v["sign_flips"]]
    assert set(flipped) == {"median_advantage_pct", "housing_minus_benchmark"}


@needs_results
def test_synthesis_the_rule_is_stable_but_the_answer_is_not():
    """The finding that survived contact with the data, in two assertions."""
    payload = _load("synthesis.json")
    # The price-to-rent rule keeps ranking metros about equally well...
    assert payload["rule_stability_range"] == pytest.approx(0.096, abs=0.02)
    assert payload["rank_spreads"]["rho_multiple_vs_outcome"]["verdict"] == (
        "stable across windows"
    )
    # ...but which metros are the good ones decays sharply.
    assert payload["metro_identity_rho_2022_vs_2015"] == pytest.approx(0.271, abs=0.03)
    assert payload["rank_spreads"]["rho_vs_2015_ordering"]["verdict"].startswith("REGIME")


@needs_results
def test_synthesis_metro_ordering_decays_monotonically_with_distance():
    """A 2015 buyer's metro picks get steadily less relevant, cohort by cohort."""
    ranks = _load("synthesis.json")["ranks"]
    series = [r["rho_vs_2015_ordering"] for r in ranks]
    assert series[0] == pytest.approx(1.0)
    assert all(a >= b - 1e-9 for a, b in zip(series[:-1], series[1:], strict=True))
    assert series[-1] < 0.35


@needs_results
def test_synthesis_housing_lost_to_the_benchmark_in_two_cohorts():
    """The 10.9% vs 9.8% headline is not a general fact about housing."""
    levels = {r["cohort"]: r for r in _load("synthesis.json")["levels"]}
    assert levels["2015-06"]["housing_minus_benchmark"] > 0
    assert levels["2019-06"]["housing_minus_benchmark"] < 0
    assert levels["2022-06"]["housing_minus_benchmark"] < -0.05
    assert levels["2022-06"]["share_beating_6040_unlevered"] < 0.02


@needs_results
def test_synthesis_track4_pooled_estimate_exceeds_both_subperiods():
    """A pooling effect, flagged so the 0.82 headline is not over-read."""
    eras = _load("synthesis.json")["era_splits"]["track4_permit_elasticity"]
    assert eras["full"]["beta"] > eras["2015-2019"]["beta"]
    assert eras["full"]["beta"] > eras["2020-2023"]["beta"]
    # And the earlier subperiod alone cannot be distinguished from zero.
    assert eras["2015-2019"]["ci"][0] < 0 < eras["2015-2019"]["ci"][1]


@needs_data
def test_t6_underwater_exits_are_flagged_not_silently_nan():
    """Negative terminal equity has no CAGR; it must be labelled, not dropped."""
    metros = t06.metro_returns(start="2022-06-30", min_months=24)
    underwater = metros[metros["underwater_at_exit"]]
    assert len(underwater) >= 1
    assert underwater["terminal_equity"].max() <= 0
    assert underwater["levered_equity_cagr"].isna().all()


# ------------------------------------------------------------------ track 8


@needs_data
def test_t8_splice_introduces_no_level_break():
    report = validate.splice_report()
    assert report["max_abs_jump"] < 0.02
    assert abs(report["median_jump"]) < 0.005
    assert report["n_metros"] > 150


@needs_data
def test_t8_fmr_level_is_unusable_but_its_ranking_is_not():
    """Why long_rent_series uses FMR growth and not FMR levels."""
    report = validate.fmr_vs_zori()
    assert report["rank_correlation"] > 0.80
    assert report["ratio_median"] == pytest.approx(0.843, abs=0.02)
    # Metro-specific level bias is wide enough to corrupt a cross-metro ranking.
    assert report["ratio_p90"] - report["ratio_p10"] > 0.2


@needs_results
def test_t8_peak_buyers_lost_overwhelmingly():
    table = {r["cohort"]: r for r in _load("track8_crash_cohorts.json")["crash_cohorts"]}
    assert table["2006-06"]["owner_win_rate"] == pytest.approx(0.043, abs=0.005)
    assert table["2006-06"]["median_advantage_pct"] < -0.4
    assert table["2010-06"]["owner_win_rate"] > 0.7  # buying the trough worked


@needs_results
def test_t8_the_rule_discriminated_enormously_in_the_crash():
    """The correction to track 2: 'ranks but does not decide' was a boom artifact."""
    protection = _load("track8_crash_cohorts.json")["rule_protection_2006"]
    assert protection["win_rate_below"] == pytest.approx(0.467, abs=0.01)
    assert protection["win_rate_at_or_above"] < 0.02
    # Below 15x was protection, not a win: the median cheap buyer still lost,
    # but by far less than the median expensive one.
    assert protection["median_advantage_below"] < 0
    assert protection["median_advantage_below"] > protection["median_advantage_at_or_above"] + 0.4
    # Cheap metros also fell far less.
    assert protection["median_drawdown_below"] > -0.05
    assert protection["median_drawdown_at_or_above"] < -0.15


@needs_results
def test_t8_conclusion_survives_the_untestable_fmr_assumption():
    payload = _load("track8_crash_cohorts.json")
    assert payload["stress_flips_conclusion"] is False
    rates = [r["owner_win_rate"] for r in payload["assumption_stress_2006"]]
    assert max(rates) < 0.15  # even a 2pp/yr FMR growth error leaves buyers losing


@needs_results
def test_synthesis_rule_discriminates_when_it_matters():
    payload = _load("synthesis.json")
    assert payload["discrimination_gap_crash_mean"] > 3 * payload["discrimination_gap_boom_mean"]
    assert payload["rho_crash_mean"] < payload["rho_boom_mean"]  # more negative = stronger


@needs_results
def test_permits_proxy_carries_no_zoning_information():
    """The correction to track 4: its groups are not supply-constraint groups."""
    zoning = _load("track45_supply.json")["track4_zoning"]
    assert abs(zoning["proxy_vs_wrluri_rho"]) < 0.12
    assert zoning["proxy_vs_wrluri_p"] > 0.10
    assert zoning["proxy_agreement_rate"] <= 0.36  # at or below the 1/3 chance rate


@needs_data
def test_t3_substitute_measure_does_not_stand_in_for_price_to_income():
    """Track 3 said it answered a different question. This measures how different."""
    report = validate.stretch_vs_price_to_income()
    assert report["n_metros"] > 300
    assert abs(report["stretch_vs_price_to_income_rho"]) < 0.30
    # Statistically detectable but substantively negligible: significance here is
    # a function of n, not of the measures agreeing.
    assert report["p_value"] < 0.05


@needs_data
def test_acs_provides_a_third_rent_series_that_agrees_with_zori():
    report = validate.acs_vs_zori()
    assert report["rank_correlation"] > 0.85
    assert report["ratio_median"] == pytest.approx(0.995, abs=0.03)


# ------------------------------------------------------------------ track 9


@needs_data
def test_t9_decomposition_is_exact():
    """price_effect + rate_effect must equal the total change, by construction."""
    parts = t09.shapley_decompose(300_000.0, 0.05, 450_000.0, 0.07)
    assert float(parts["price_effect"] + parts["rate_effect"]) == pytest.approx(
        float(parts["total_change"]), rel=1e-12
    )


@needs_data
def test_t9_decomposition_is_order_independent():
    """A one-sided decomposition would let the ordering pick the answer."""
    forward = t09.shapley_decompose(200_000.0, 0.04, 400_000.0, 0.07)
    backward = t09.shapley_decompose(400_000.0, 0.07, 200_000.0, 0.04)
    assert float(forward["price_effect"]) == pytest.approx(
        -float(backward["price_effect"]), rel=1e-12
    )
    assert float(forward["rate_effect"]) == pytest.approx(
        -float(backward["rate_effect"]), rel=1e-12
    )


@needs_data
def test_t9_required_payment_matches_the_amortization_schedule():
    from vintagerisk.tracks.t02_rent_vs_buy import amortization

    payment, _ = amortization(400_000.0 * 0.8, 0.06, 30)
    assert float(t09.required_payment(400_000.0, 0.06)) == pytest.approx(payment, rel=1e-10)


@needs_results
def test_t9_the_long_run_is_a_price_story():
    episodes = {r["episode"]: r for r in _load("track9_affordability.json")["episodes"]}
    full = episodes["full_2003_2023"]
    assert full["median_price_share"] == pytest.approx(0.822, abs=0.03)
    assert full["median_price_effect"] > 4 * full["median_rate_effect"]


@needs_results
def test_t9_but_the_recent_collapse_was_a_rate_shock_everywhere():
    episodes = {r["episode"]: r for r in _load("track9_affordability.json")["episodes"]}
    tightening = episodes["tightening_2021_2023"]
    assert tightening["median_rate_effect"] > 2 * tightening["median_price_effect"]
    # Not a single metro in the sample escaped it.
    assert tightening["metros_where_rate_dominates"] == tightening["n_metros"]


@needs_results
def test_t9_falling_rates_absorbed_part_of_the_2010s_price_run():
    episodes = {r["episode"]: r for r in _load("track9_affordability.json")["episodes"]}
    zirp = episodes["zirp_2011_2021"]
    assert zirp["median_rate_effect"] < 0 < zirp["median_price_effect"]
    assert zirp["median_price_share"] > 1.0  # rates offset, so price share exceeds 100%


@needs_results
def test_t9_payment_peaked_after_price_in_the_bubble():
    peaks = _load("track9_affordability.json")["peaks"]
    assert peaks["bubble_era_price_peak"] == "2006-12"
    assert peaks["bubble_era_payment_peak"] > peaks["bubble_era_price_peak"]


@needs_results
def test_t9_illustration_was_replaced_by_a_real_denominator():
    """The ILLUSTRATION guard is retired because the thing it guarded is gone.

    Track 9 once assumed one national wage growth rate and labelled the output as
    not-a-finding. QCEW replaced that with local pay varying by metro and year, so
    the correct test is that the real series exists and the placeholder does not.
    """
    payload = _load("track9_affordability.json")
    assert "income_illustration" not in payload
    assert payload["ratio_episodes"] and payload["least_affordable"]
    assert "covered worker" in payload["caveat"]


# ----------------------------------------------------------------- track 10


@needs_data
def test_t10_wage_series_is_deduplicated_and_complete():
    """The 2021 vintage upstream is the file concatenated with itself."""
    wages = ingest.qcew_metro()
    assert not wages.duplicated(subset=["cbsa", "year"]).any()
    assert wages["year"].min() == 2000 and wages["year"].max() == 2021
    by_year = wages.groupby("year")["employment"].sum()
    # A doubled year would show as a 2x cliff against its neighbours.
    ratios = (by_year / by_year.shift(1)).dropna()
    assert ratios.max() < 1.2


@needs_results
def test_t10_lookahead_inflates_the_result():
    """Full-sample metro effects let the future define the metro's own norm."""
    check = _load("track10_price_to_wage.json")["lookahead_check"]
    rows = {r["horizon_years"]: r for r in check["rows"]}
    assert rows[3]["beta_inflation"] == pytest.approx(1.54, abs=0.1)
    assert rows[3]["r2_full_sample_fe"] > 2 * rows[3]["r2_expanding_window"]
    assert check["median_beta_inflation"] > 1.1


@needs_results
def test_t10_the_wage_denominator_does_essentially_nothing():
    """The central negative result: this is price reversion, not income reversion."""
    check = _load("track10_price_to_wage.json")["denominator_check"]
    assert check["max_r2_gain_from_wages"] < 0.05
    for row in check["rows"]:
        assert abs(row["beta_price_to_wage"] - row["beta_price_only"]) < 0.05


@needs_results
def test_t10_reversion_is_real_but_modest_once_lookahead_is_removed():
    headline = {r["horizon_years"]: r for r in _load("track10_price_to_wage.json")["headline_expanding_window"]}
    assert headline[3]["beta_ci_high"] < 0  # reversion, not momentum
    assert headline[3]["beta_per_log_point"] == pytest.approx(-0.154, abs=0.02)
    assert headline[5]["beta_per_log_point"] == pytest.approx(-0.217, abs=0.03)
    assert headline[3]["r_squared"] < 0.20


@needs_results
def test_t10_2020_wage_jump_is_composition_not_raises():
    check = _load("track10_price_to_wage.json")["pandemic_composition"]
    rows = {r["year"]: r for r in check["rows"]}
    assert rows[2020]["median_wage_growth"] > 2 * rows[2019]["median_wage_growth"]
    assert rows[2020]["median_emp_growth"] < -0.03
    assert check["pandemic_corr"] < check["normal_year_corr"]


@needs_results
def test_t10_result_survives_removing_the_shared_price_term():
    lagged = _load("track10_price_to_wage.json")["lagged_regressor"]
    assert lagged["all_survive_lagging"] is True


@needs_data
def test_t9_three_way_decomposition_is_exact():
    parts = t09.shapley_decompose_ratio(
        300_000.0, 0.05, 60_000.0, 450_000.0, 0.07, 70_000.0
    )
    total = parts["price_effect"] + parts["rate_effect"] + parts["wage_effect"]
    assert float(total) == pytest.approx(float(parts["total_change"]), rel=1e-12)


@needs_data
def test_t9_three_way_decomposition_is_order_independent():
    forward = t09.shapley_decompose_ratio(200_000.0, 0.04, 50_000.0, 400_000.0, 0.07, 65_000.0)
    backward = t09.shapley_decompose_ratio(400_000.0, 0.07, 65_000.0, 200_000.0, 0.04, 50_000.0)
    for key in ("price_effect", "rate_effect", "wage_effect"):
        assert float(forward[key]) == pytest.approx(-float(backward[key]), rel=1e-12)


@needs_results
def test_t9_wages_offset_a_large_share_of_the_long_run_rise():
    episodes = {r["episode"]: r for r in _load("track9_affordability.json")["ratio_episodes"]}
    full = episodes["full_2003_2021"]
    assert full["wage_effect"] < 0  # wages push the ratio down
    assert full["ratio_end"] < full["ratio_start"]  # ...enough to reverse it


@needs_results
def test_t9_payment_and_ratio_agree_on_the_common_window():
    """Guards a correction: they agree where both exist.

    An earlier version of this claimed dividing by pay moved the peak by sixteen
    years. That compared the annual ratio (which stops in 2021 with QCEW) against
    the monthly payment series (which runs to 2023) — two different windows. On
    the window where both exist, both peak in 2006. The divergence is a fact
    about coverage, not about the measure.
    """
    worst = _load("track9_affordability.json")["least_affordable"]
    assert worst["worst_year_by_ratio"] == 2006
    assert worst["worst_year_by_payment"] == worst["worst_year_by_ratio"]
    # 2021 was materially more affordable than the 2006 peak on this measure.
    assert worst["ratio_2021"] < 0.7 * worst["ratio_2006"]


@needs_results
def test_t9_the_2005_reading_does_not_obviously_survive_to_2023():
    """QCEW ends in 2021, right before the largest payment shock in the sample."""
    bracket = _load("track9_affordability.json")["post_2021_bracket"]
    assert bracket["breakeven_wage_growth_vs_peak"] == pytest.approx(0.057, abs=0.01)
    # At zero wage growth 2023 is clearly worse than the observed peak.
    assert bracket["ratio_2023_bracket"]["wage_growth_0%"] > bracket["ratio_at_peak"]
    assert bracket["peak_year"] == 2006


@needs_results
def test_t10_null_is_invariant_to_denominator_level_not_growth():
    """Narrows exactly which better income series could overturn track 10."""
    check = _load("track10_price_to_wage.json")["denominator_invariance"]
    assert check["level_rescale_shift"] == pytest.approx(0.0, abs=1e-9)
    assert check["growth_drift_shift"] > 0.01


@needs_results
def test_generated_tables_are_current():
    """A stale table cell is as wrong as a stale claim, and there are more of them."""
    import subprocess

    root = Path(__file__).resolve().parents[1]
    result = subprocess.run(
        [sys.executable, str(root / "scripts" / "generate_tables.py"), "--check"],
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, result.stdout + result.stderr


@needs_results
def test_t4_incomplete_population_file_was_biasing_the_elasticity():
    """Found while building the per-metro brief: San Diego, Tampa and Austin
    were silently absent from tracks 4 and 5."""
    check = _load("track45_supply.json")["track4_coverage"]
    assert check["metros_recovered"] >= 60
    assert check["restored_sample"]["n_metros"] > check["census_population_only"]["n_metros"]
    # The omission was not innocuous: it pushed the estimate up by ~13%.
    assert check["beta_shift"] < -0.05


@needs_data
def test_cbsa_renumbering_is_handled():
    """Los Angeles is the second largest metro and was missing from every
    wage-based result because HUD and Census number its CBSA differently."""
    wages = ingest.qcew_metro()
    crosswalk = ingest.crosswalk()
    covered = set(wages["cbsa"])
    assert 31080 in covered, "Los Angeles missing from the wage series"
    # Judge coverage on the metros that can actually appear in a wage-based
    # result: two of the top 100 have no ZHVI price series upstream at all.
    from vintagerisk import coverage as coverage_module

    priced = set(crosswalk["metro"]) - set(coverage_module.KNOWN_PRICE_GAPS)
    top100 = crosswalk[crosswalk["metro"].isin(priced)].nsmallest(100, "size_rank")
    assert top100["cbsa"].isin(covered).mean() == 1.0


@needs_results
def test_no_analysis_drops_a_large_metro_without_explanation():
    """The guard that would have caught Los Angeles vanishing from the wage series.

    Every earlier coverage bug here was a join that silently dropped rows, and
    every one passed the whole suite, because tests checked what was present.
    """
    audit = _load("track1_validation.json")["coverage_audit"]
    assert len(audit) >= 7
    for frame in audit:
        assert not frame["unexplained"], f"{frame['frame']} drops {frame['unexplained']}"
        assert not frame["absences"].get("failed_cbsa_join"), frame["frame"]
        assert frame["covered"] >= 0.95, f"{frame['frame']} only reaches {frame['covered']:.0%}"


@needs_results
def test_t7_three_year_momentum_is_a_composition_artifact():
    """The deepest correction in the repo: track 3's 3-year headline does not
    survive holding the metro set fixed."""
    check = _load("track7_falsification.json")["panel_composition"]
    rows = {r["horizon_years"]: r for r in check["rows"]}
    assert rows[3]["verdict_survives"] is False
    assert rows[3]["ci_balanced"][0] < 0 < rows[3]["ci_balanced"][1]
    assert rows[3]["attenuation"] > 0.3
    # Ten-year reversion is untouched by the same restriction.
    assert rows[10]["verdict_survives"] is True
    assert abs(rows[10]["attenuation"]) < 0.15


@needs_results
def test_t7_entry_timing_dominates_metro_size():
    """Rules out the simpler explanation that small metros just behave differently."""
    check = _load("track7_falsification.json")["panel_composition"]
    assert check["entry_timing_gap"] > 2 * check["size_gap"]
    groups = check["three_year_by_subgroup"]
    assert groups["late_entrants"]["ci"][0] > groups["early_entrants"]["ci"][1]


@needs_results
def test_t7_late_entrant_share_rises_with_the_sample():
    """The mechanism: composition and era are entangled by construction."""
    shares = _load("track7_falsification.json")["panel_composition"][
        "late_entrant_share_by_year"
    ]
    years = sorted(int(y) for y in shares)
    assert shares[str(years[0])] == pytest.approx(0.0, abs=0.01)
    assert shares[str(years[-1])] > 0.25


@needs_results
def test_era_flip_survives_balancing_but_composition_amplifies_it():
    """Both effects are real; neither alone explains track 3's headline."""
    splits = _load("synthesis.json")["era_splits"]
    full, balanced = splits["track3_stretch_3y"], splits["track3_stretch_3y_balanced"]
    # The sign flip by era holds on a balanced panel.
    assert balanced["2010-2014"]["beta"] < 0 < balanced["2015-2021"]["beta"]
    # But composition inflates the positive era and the pooled estimate.
    assert balanced["2015-2021"]["beta"] < full["2015-2021"]["beta"]
    assert balanced["full"]["beta"] < full["full"]["beta"]


@needs_results
def test_t5_null_is_not_robust_to_panel_composition():
    """The mirror of track 3: balancing destroyed a finding there and creates
    one here. Both mean the results are composition-sensitive."""
    check = _load("track45_supply.json")["composition"]
    assert check["track5"]["all"]["excludes_zero"] is False
    assert check["track5"]["balanced"]["excludes_zero"] is True
    assert check["track5"]["balanced"]["ci"][1] < 0  # a real negative effect
    assert check["track5_null_robust"] is False


@needs_results
def test_t4_elasticity_is_robust_to_panel_composition():
    check = _load("track45_supply.json")["composition"]
    assert check["track4_sign_robust"] is True
    for variant in ("all", "balanced"):
        assert check["track4"][variant]["ci"][0] > 0


@needs_data
def test_synthesis_cohort_comparison_is_not_a_composition_artifact():
    """The 98%-versus-15% headline compares cohorts with slightly different
    metro sets; restricting to the shared set must not change it."""
    from vintagerisk import synthesis

    sets, rates = {}, {}
    for start, min_months in synthesis.COHORTS:
        outcomes = t02.cohort_outcomes(start=start, min_months=min_months)
        sets[start] = set(outcomes["metro"])
        rates[start] = outcomes
    common = set.intersection(*sets.values())
    # The 2015 cohort is the binding set: 171 metros observed in June 2015.
    assert len(common) >= 165
    for outcomes in rates.values():
        shared = outcomes[outcomes["metro"].isin(common)]
        assert abs(shared["owner_won"].mean() - outcomes["owner_won"].mean()) < 0.03


@needs_results
def test_composition_fragility_is_confined_to_short_horizons():
    """The cross-track pattern: 3-5 year results move with the metro set,
    10-year and decade-cohort results do not."""
    check = _load("synthesis.json")["composition_robustness"]
    assert check["n_fragile"] == 2
    fragile = " ".join(check["fragile"])
    assert "3y" in fragile and "rent growth" in fragile
    survivors = [r for r in check["rows"] if r["survives"]]
    assert any("10y" in r["finding"] for r in survivors)
    assert any("5y" in r["finding"] for r in survivors)  # track 10 survives


@needs_results
def test_fragile_findings_move_in_opposite_directions():
    """One loses significance, the other gains it; a single 'robustness' verdict
    would obscure that."""
    rows = {r["finding"]: r for r in _load("synthesis.json")["composition_robustness"]["rows"]}
    momentum = rows["track 3: stretch predicts growth, 3y"]
    null = rows["track 5: permits vs rent growth (null)"]
    assert abs(momentum["balanced"]) < abs(momentum["full"])  # weakens
    assert abs(null["balanced"]) > abs(null["full"])  # strengthens


# ------------------------------------------------- specification curves


@needs_results
def test_specification_curve_track10_holds_everywhere():
    curve = _load("specification_curves.json")["track10_reversion_5y"]
    assert curve["n_specifications"] == 36
    assert curve["share_significant_and_same_sign"] == 1.0
    assert curve["max_beta"] < 0


@needs_results
def test_specification_curve_track3_hinges_on_one_choice():
    """Half the grid disagrees, and it is entirely the measure choice."""
    curve = _load("specification_curves.json")["track3_reversion_10y"]
    assert curve["share_significant_and_same_sign"] == pytest.approx(0.5, abs=0.05)
    assert curve["influence"]["most_influential"] == "measure"
    # Every other choice is an order of magnitude less influential.
    by_choice = curve["influence"]["by_choice"]
    others = [v["spread"] for k, v in by_choice.items() if k != "measure"]
    assert by_choice["measure"]["spread"] > 5 * max(others)
    # And conditional on the independently justified measure, it is unanimous.
    assert curve["conditional_on_justified_measure"]["share_significant_and_same_sign"] == 1.0


@needs_results
def test_specification_curve_flags_inert_levers():
    """A setting that moves neither coefficient nor sample size was never
    connected. Two levers here looked identical to that and only one was a bug."""
    payload = _load("specification_curves.json")
    t3 = payload["track3_reversion_10y"]["influence"]
    t10 = payload["track10_reversion_5y"]["influence"]
    # min_history was inert until the default-argument binding was fixed.
    assert t3["inert_choices"] == []
    # exclude_pandemic is legitimately inert: the 5y horizon already ends in 2016.
    assert t10["inert_choices"] == ["exclude_pandemic"]
    assert t10["by_choice"]["exclude_pandemic"]["sample_size_spread"] == 0.0


@needs_results
def test_lever_audit_runs_in_the_build_and_passes():
    audit = _load("track1_validation.json")["lever_audit"]
    assert len(audit) >= 15
    broken = [entry["name"] for entry in audit if not entry["ok"]]
    assert not broken, f"disconnected parameters recorded in results: {broken}"


# ------------------------------------------------------- out-of-sample


@needs_results
def test_no_finding_has_out_of_sample_ordering_skill():
    """The governing caveat of the whole repo."""
    payload = _load("holdout.json")
    assert payload["n_findings_with_cross_sectional_skill"] == 0
    assert payload["track10"]["share_with_cross_sectional_skill"] == 0.0


@needs_results
def test_track10_apparent_oos_success_is_a_level_effect():
    """It beats a naive forecaster on levels and is worse than useless on order."""
    t10 = _load("holdout.json")["track10"]
    assert t10["share_beating_train_mean"] == 1.0
    assert t10["median_r2_vs_train_mean"] > 0.2
    assert t10["median_r2_within_year"] < -0.3


@needs_results
def test_the_mechanism_is_decay_not_reversal():
    """A reversed signal and an over-applied one need different responses."""
    decay = _load("holdout.json")["within_year_decay"]
    assert decay["signal_inverted"] is False
    assert decay["attenuation_factor"] > 2.5
    assert decay["early"]["within_year_r2"] > 10 * decay["late"]["within_year_r2"]


@needs_results
def test_ten_year_finding_is_reported_untestable_not_passed():
    """Manufacturing a split would train the model on what it must predict."""
    payload = _load("holdout.json")["track3_10y"]
    assert payload["n_splits"] == 0
    assert "why_untestable" in payload


# ---------------------------------------------------------------- track 11


@needs_results
def test_t11_ten_year_reversion_replicates_internationally():
    payload = _load("track11_international.json")
    by_horizon = {r["horizon_years"]: r for r in payload["reversion_country_blocked"]}
    assert by_horizon[10]["ci_high"] < 0  # reversion at ten years
    assert by_horizon[5]["ci_low"] < 0 < by_horizon[5]["ci_high"]  # nothing at five
    # Robust to the blocking choice, which is not obvious with only 16 countries.
    year_blocked = {r["horizon_years"]: r for r in payload["reversion_year_blocked"]}
    assert year_blocked[10]["ci_high"] < 0


@needs_results
def test_t11_reversion_is_entirely_pre_1950():
    """The serious qualification: the surviving US finding does not replicate in
    the era the US data actually covers."""
    eras = _load("track11_international.json")["era_split_10y"]
    assert eras["pre_1950"]["ci_high"] < 0
    assert eras["post_1950"]["ci_low"] < 0 < eras["post_1950"]["ci_high"]
    assert eras["post_1970"]["ci_low"] < 0 < eras["post_1970"]["ci_high"]
    # Not a power problem: the null era has the larger sample.
    assert eras["post_1950"]["n_observations"] > eras["pre_1950"]["n_observations"]


@needs_results
def test_t11_fifteen_x_rule_is_nearly_extinct():
    history = _load("track11_international.json")["price_to_rent_history"]
    assert history["share_below_15x_pre_1950"] > 0.25
    assert history["share_below_15x_since_2000"] < 0.02
    assert history["median_since_2000"] > history["median_pre_1950"] + 5


@needs_data
def test_t11_rent_ipolated_is_a_flag_not_a_rent_series():
    """A naming trap: reading it as rent yields a four-country panel of ones."""
    import pandas as pd

    from vintagerisk.fetch import fetch

    raw = pd.read_excel(fetch("jst_r4"), sheet_name="Data")
    flag = raw["rent_ipolated"].dropna()
    assert set(flag.unique()) <= {0.0, 1.0}
    assert len(flag) < 100  # a rent series would have thousands


@needs_data
def test_jst_is_excluded_from_exports():
    """CC BY-NC-SA, unlike everything else here, so it must not be redistributed."""
    export_script = (Path(__file__).resolve().parents[1] / "scripts" / "export_data.py").read_text()
    table_block = export_script.split("TABLES = {")[1].split("}")[0]
    assert "jst" not in table_block.lower()
    assert "case_shiller" not in table_block.lower()


# ------------------------------------------------------------------ track 12


@needs_results
def test_t12_fmr_growth_lags_acs_rent_growth_by_three_years():
    """FMR dated to its fiscal year behaves like rent from about three years earlier."""
    fmr = _load("track12_second_series.json")["fmr_vs_acs"]
    by_lag = {r["lag_years"]: r["within_year_corr"] for r in fmr["annual_by_lag"]}
    assert fmr["best_lag_years"] == 3
    assert abs(by_lag[0]) < 0.1
    assert by_lag[3] > 0.25
    assert by_lag[3] > max(by_lag[0], by_lag[1], by_lag[2]) + 0.2


@needs_results
def test_t12_lag_beats_the_zori_benchmark_and_the_placebo():
    payload = _load("track12_second_series.json")
    lag3 = payload["fmr_vs_acs"]["best_lag_corr"]
    assert lag3 > payload["acs_vs_zori"]["annual_within_year_corr"]
    placebo = payload["placebo"]["annual_at_best_lag"]
    assert placebo["observed"] > 3 * placebo["null_p975"]
    assert placebo["p_value"] < 0.01


@needs_results
def test_t12_track8_survives_a_second_rent_series():
    rerun = _load("track12_second_series.json")["track8_rerun"]
    assert rerun["any_majority_flip"] is False
    assert rerun["rule_still_discriminates_everywhere"] is True
    assert rerun["max_win_rate_shift"] < 0.05
    assert rerun["max_rho_shift"] < 0.1
    for row in rerun["rows"]:
        assert row["n_metros_fmr"] == row["n_metros_acs"]


@needs_results
def test_t12_income_swap_leaves_the_track10_null_intact():
    payload = _load("track12_second_series.json")
    swap = payload["denominator_swap"]
    assert swap["null_survives"] is True
    assert swap["max_beta_shift"] < 0.01
    assert swap["max_r2_gain_acs"] < 0.03
    # The swap was a live test: scrambling the same denominator moves more.
    power = payload["swap_power_check"]
    assert power["share_scrambled_moving_more"] > 0.9
    assert power["real_swap_shift"] < power["scrambled_shift_median"]


@needs_results
def test_t12_qcew_did_not_outgrow_median_household_income_before_2020():
    """Track 10's guess about its denominator, tested and found wrong pre-pandemic."""
    gap = _load("track12_second_series.json")["income_growth_gap"]
    assert gap["qcew_grew_faster_pre_pandemic"] is False
    windows = {w["window"]: w for w in gap["windows"]}
    assert windows["2009-2019"]["qcew_minus_acs"]["mean"] < 0
    assert windows["2009-2021"]["qcew_minus_acs"]["mean"] > 0
    assert gap["metro_gap_sd_pre_pandemic"] < gap["track10_stress_sd"]


@needs_data
def test_acs_annual_has_unique_metro_years_and_separates_santa_barbara():
    """The duplicate guard in ``acs_annual`` is what exposed the backwards
    Santa Barbara renumbering; pin both the guard's invariant and the fix."""
    acs = ingest.acs_annual()
    assert not acs.duplicated(subset=["cbsa", "year"]).any()
    assert 2020 not in set(acs["year"])
    assert {42200, 42220} <= set(acs["cbsa"])  # Santa Barbara and Santa Rosa
    permits = ingest.permits()
    assert 42200 in set(permits["cbsa"])
