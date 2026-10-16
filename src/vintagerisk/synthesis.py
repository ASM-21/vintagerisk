"""Cross-track synthesis: which of these results are laws, and which are regimes?

Each track was built and defended on its own. Reading them together, the same
shape recurs: the headline *levels* move enormously when the window moves, while
the *rankings* inside each window barely move at all. That is one claim, it spans
tracks 2, 3, 4, and 6, and it is checkable, so it is computed here rather than
asserted in a README.

The distinction matters practically. A level statistic answers "should I buy?"
and a rank statistic answers "if I buy, where?".

The result is not the tidy one. Levels are indeed regime-dependent, and two of
four flip sign outright. But the rank family splits in two, and only half of it
is stable: the price-to-rent rule keeps ordering metros about equally well in
every cohort, while WHICH metros are the good ones decays sharply (the 2022
ordering correlates 0.27 with 2015's). A durable rule, applied to a
non-durable answer.

TWO FAMILIES OF STATISTIC:

  LEVEL statistics are absolute outcomes: the share of metros where owning beat
  renting, the median return, whether housing beat a 60/40 portfolio. These are
  what people quote.

  RANK statistics are orderings: the correlation between the price-to-rent
  multiple and the eventual outcome, or between one cohort's metro ordering and
  another's. These are what people implicitly rely on when they pick a city.

The test in both cases is the same: recompute over shifted windows and measure
the spread. A statistic whose sign flips across windows is not a fact about
housing, it is a fact about a period.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from scipy import stats

from .tracks import t02_rent_vs_buy as t02
from .tracks import t03_stretch_reversion as t03
from .tracks import t04_t05_supply as t45
from .tracks import t06_owner_returns as t06
from .tracks import t08_crash_cohorts as t08

#: (purchase date, minimum months that must be held to be included)
COHORTS = [
    ("2015-06-30", 96),
    ("2017-06-30", 72),
    ("2019-06-30", 60),
    ("2021-06-30", 36),
    ("2022-06-30", 24),
]


def _spread(values) -> dict:
    """Summarise how far a statistic travels across windows."""
    arr = np.asarray([v for v in values if v is not None and np.isfinite(v)], dtype=float)
    if arr.size == 0:
        return {"min": None, "max": None, "range": None, "sign_flips": None}
    return {
        "min": float(arr.min()),
        "max": float(arr.max()),
        "range": float(arr.max() - arr.min()),
        "sign_flips": bool(arr.min() < 0 < arr.max()),
        "max_over_min_abs": float(np.abs(arr).max() / np.abs(arr).min())
        if np.abs(arr).min() > 1e-12
        else None,
    }


# ------------------------------------------------------------------ levels


def level_statistics() -> pd.DataFrame:
    """Headline level statistics from tracks 2 and 6, recomputed per cohort."""
    rows = []
    for start, min_months in COHORTS:
        outcomes = t02.cohort_outcomes(start=start, min_months=min_months)
        heuristic = t02.heuristic_test(outcomes)
        returns = t06.run(start=start, min_months=min_months)
        rows.append(
            {
                "cohort": start[:7],
                "mortgage_rate": outcomes.attrs["mortgage_rate"],
                "months_held": int(outcomes["months_held"].median()),
                "n_metros": len(outcomes),
                # track 2
                "owner_win_rate": heuristic["overall_win_rate"],
                "median_advantage_pct": float(outcomes["final_advantage_pct_of_price"].median()),
                # track 6
                "benchmark_6040_cagr": returns["benchmark_6040_cagr"],
                "median_unlevered_cagr": returns["median_unlevered_cagr"],
                "housing_minus_benchmark": returns["median_unlevered_cagr"]
                - returns["benchmark_6040_cagr"],
                "share_beating_6040_unlevered": returns["share_metros_beating_6040_unlevered"],
            }
        )
    return pd.DataFrame(rows)


# ------------------------------------------------------------------ ranks


def rank_statistics() -> pd.DataFrame:
    """Rank statistics per cohort, plus how stably metros rank against 2015."""
    per_cohort = {}
    rows = []
    for start, min_months in COHORTS:
        outcomes = t02.cohort_outcomes(start=start, min_months=min_months)
        heuristic = t02.heuristic_test(outcomes)
        per_cohort[start] = outcomes.set_index("metro")["final_advantage_pct_of_price"]
        rows.append(
            {
                "cohort": start[:7],
                "rho_multiple_vs_outcome": heuristic["spearman_rho"],
                "n_metros": len(outcomes),
            }
        )
    frame = pd.DataFrame(rows)

    base = per_cohort[COHORTS[0][0]]
    stability = []
    for start, _ in COHORTS:
        other = per_cohort[start]
        shared = base.index.intersection(other.index)
        rho = (
            float(stats.spearmanr(base.loc[shared], other.loc[shared]).statistic)
            if len(shared) > 10
            else np.nan
        )
        stability.append({"cohort": start[:7], "rho_vs_2015_ordering": rho, "n_shared": len(shared)})
    return frame.merge(pd.DataFrame(stability), on="cohort")


# ------------------------------------------------------- era splits, tracks 3/4


def era_splits(n_boot: int = 200) -> dict:
    """Track 3's stretch coefficient and track 4's elasticity, by era.

    Track 5 is deliberately absent: its forward three-year window already ends in
    2020, so splitting it further leaves too few metro-years to say anything. A
    subperiod estimate there would be noise dressed as a comparison.
    """
    obs = t03.build_observations()
    # Track 7's composition attack showed the 3-year coefficient is carried by
    # metros that entered the panel late, so the era split below is reported for
    # a balanced panel as well: otherwise "era" absorbs a composition effect.
    from .tracks.t07_falsification import early_entrants

    balanced_metros = early_entrants()
    eras = {
        "full": obs,
        "2010-2014": obs[obs["date"].between("2009-12-31", "2014-12-31")],
        "2015-2021": obs[obs["date"] > pd.Timestamp("2014-12-31")],
    }
    stretch = {}
    for name, frame in eras.items():
        if len(frame.dropna(subset=["stretch", "fwd_3y"])) < 500:
            continue
        fit = t03.regress_horizon(frame, 3, n_boot=n_boot)
        stretch[name] = {
            "beta": fit["beta_per_sigma"],
            "ci": [fit["beta_ci_low"], fit["beta_ci_high"]],
            "n": fit["n_observations"],
        }

    annual = t45.annual_metro_frame()
    supply = {}
    for name, frame in {
        "full": annual,
        "2015-2019": annual[annual["year"] <= 2019],
        "2020-2023": annual[annual["year"] >= 2020],
    }.items():
        fit = t45._fit(frame, ["price_growth_lag1"], "log_permits_per_1k", n_boot=n_boot)
        supply[name] = {
            "beta": fit["beta"]["price_growth_lag1"],
            "ci": [fit["ci_low"]["price_growth_lag1"], fit["ci_high"]["price_growth_lag1"]],
            "n": fit["n_observations"],
        }

    balanced = {}
    for name, frame in eras.items():
        sub = frame[frame["metro"].isin(balanced_metros)]
        if len(sub.dropna(subset=["stretch", "fwd_3y"])) < 500:
            continue
        fit = t03.regress_horizon(sub, 3, n_boot=n_boot)
        balanced[name] = {"beta": fit["beta_per_sigma"], "n": fit["n_observations"]}

    return {
        "track3_stretch_3y": stretch,
        "track3_stretch_3y_balanced": balanced,
        "track3_spread": _spread([v["beta"] for v in stretch.values()]),
        "track4_permit_elasticity": supply,
        "track4_spread": _spread([v["beta"] for v in supply.values()]),
        "track5_note": "not split: the 3-year forward window already ends in 2020",
    }


# ------------------------------------------------------------------ verdict


def rule_across_all_regimes() -> pd.DataFrame:
    """The rule's rank correlation in every cohort available, boom and bust.

    Tracks 2 and this module originally saw only 2015-2022, all of them rising
    markets, and concluded the rule "ranks but does not decide". Track 8 added
    2006-2010. Adding a falling market changes that conclusion, so the combined
    view lives here rather than in either track alone.
    """
    rows = []
    for start in t08.CRASH_COHORTS:
        outcomes = t08.cohort_outcomes(start)
        summary = t02.heuristic_test(outcomes)
        rows.append(
            {
                "cohort": start[:7],
                "era": "crash",
                "rho": summary["spearman_rho"],
                "win_rate": summary["overall_win_rate"],
                "win_below_15x": summary["win_rate_below"],
                "win_at_or_above_15x": summary["win_rate_at_or_above"],
            }
        )
    for start, min_months in COHORTS:
        outcomes = t02.cohort_outcomes(start=start, min_months=min_months)
        summary = t02.heuristic_test(outcomes)
        rows.append(
            {
                "cohort": start[:7],
                "era": "boom",
                "rho": summary["spearman_rho"],
                "win_rate": summary["overall_win_rate"],
                "win_below_15x": summary["win_rate_below"],
                "win_at_or_above_15x": summary["win_rate_at_or_above"],
            }
        )
    frame = pd.DataFrame(rows)
    frame["discrimination_gap"] = frame["win_below_15x"] - frame["win_at_or_above_15x"]
    return frame.sort_values("cohort").reset_index(drop=True)


def _verdict(spread: dict) -> str:
    if spread["range"] is None:
        return "not computable"
    if spread["sign_flips"]:
        return "REGIME: sign flips across windows"
    if spread["max_over_min_abs"] and spread["max_over_min_abs"] > 2.0:
        return "REGIME: magnitude varies more than 2x"
    return "stable across windows"


def run() -> dict:
    levels = level_statistics()
    ranks = rank_statistics()
    eras = era_splits()

    level_spreads = {
        "owner_win_rate": _spread(levels["owner_win_rate"]),
        "median_advantage_pct": _spread(levels["median_advantage_pct"]),
        "housing_minus_benchmark": _spread(levels["housing_minus_benchmark"]),
        "share_beating_6040_unlevered": _spread(levels["share_beating_6040_unlevered"]),
    }
    rank_spreads = {
        "rho_multiple_vs_outcome": _spread(ranks["rho_multiple_vs_outcome"]),
        "rho_vs_2015_ordering": _spread(ranks["rho_vs_2015_ordering"]),
    }

    # Averaging the two rank statistics into one number would be wrong: they
    # measure different things and only one of them is stable. Keep them apart.
    #
    #   rho_multiple_vs_outcome  = does the RULE keep ranking metros well?
    #   rho_vs_2015_ordering     = are the same METROS still the good ones?
    #
    # The first is stable and the second decays badly. An average of the two
    # would report "ranks are moderately stable", which is true of neither.
    rule_stability = rank_spreads["rho_multiple_vs_outcome"]
    mean_level_range = float(np.mean([s["range"] for s in level_spreads.values()]))

    ordering = ranks.set_index("cohort")["rho_vs_2015_ordering"]
    all_regimes = rule_across_all_regimes()
    crash = all_regimes[all_regimes["era"] == "crash"]
    boom = all_regimes[all_regimes["era"] == "boom"]

    # Track 4's full-window estimate sits above BOTH subperiod estimates, which
    # is a pooling effect rather than a stronger signal. Flag it rather than
    # letting the 0.82 headline stand unqualified.
    t4 = eras["track4_permit_elasticity"]
    t4_pooling_flag = bool(
        t4["full"]["beta"] > t4["2015-2019"]["beta"] and t4["full"]["beta"] > t4["2020-2023"]["beta"]
    )

    return {
        "levels": levels.to_dict(orient="records"),
        "ranks": ranks.to_dict(orient="records"),
        "level_spreads": {k: {**v, "verdict": _verdict(v)} for k, v in level_spreads.items()},
        "rank_spreads": {k: {**v, "verdict": _verdict(v)} for k, v in rank_spreads.items()},
        "era_splits": eras,
        "composition_robustness": composition_robustness(),
        "mean_level_range": mean_level_range,
        "rule_stability_range": rule_stability["range"],
        "metro_identity_rho_2022_vs_2015": float(ordering.loc["2022-06"]),
        "track4_full_window_exceeds_both_subperiods": t4_pooling_flag,
        "rule_across_all_regimes": all_regimes.to_dict(orient="records"),
        "discrimination_gap_crash_mean": float(crash["discrimination_gap"].mean()),
        "discrimination_gap_boom_mean": float(boom["discrimination_gap"].mean()),
        "rho_crash_mean": float(crash["rho"].mean()),
        "rho_boom_mean": float(boom["rho"].mean()),
        "conclusion": (
            "Every level statistic is regime-dependent and two of four flip sign. "
            "The RULE is stable: the price-to-rent multiple's rank correlation with "
            f"outcomes stays within {rule_stability['range']:.2f} across all five "
            "cohorts. But metro IDENTITY is not stable: the 2022 cohort's ordering "
            f"correlates only {ordering.loc['2022-06']:.2f} with the 2015 cohort's. "
            "So the panel supports 'cheap relative to rent tends to do better' as a "
            "durable rule, and does NOT support 'these particular metros are the "
            "good ones' as a durable answer. Adding the 2006-2010 crash cohorts "
            f"sharpens this: the rule's win-rate gap averages "
            f"{crash['discrimination_gap'].mean():.0%} in falling markets against "
            f"{boom['discrimination_gap'].mean():.0%} in rising ones, so it "
            "discriminates precisely when the decision is costly."
        ),
    }


def composition_robustness() -> dict:
    """Which findings survive holding the metro set fixed, across every track.

    Panel composition turned out to be a second axis of fragility alongside
    regime, and it cuts both ways: balancing the panel destroys track 3's
    three-year momentum and creates an effect where track 5 reported a null. A
    per-track footnote would let a reader meet one of these and not the other, so
    the whole picture lives here.

    The pattern worth noticing is that the durable findings are the long-horizon
    ones. Everything that depends on a three-to-five year window moves when the
    metro set moves; the ten-year reversion and the decade-scale cohort outcomes
    do not.
    """
    from .tracks import t04_t05_supply as t45
    from .tracks import t07_falsification as t07
    from .tracks import t10_price_to_wage as t10

    comp = t45.composition_check()
    panel = t07.attack_panel_composition()
    by_horizon = {r["horizon_years"]: r for r in panel["rows"]}

    balanced_metros = t07.early_entrants()
    ptw = t10.price_to_wage_panel()
    ptw = ptw.assign(ptw_exp=t10.expanding_deviation(ptw, "log_ptw"))
    t10_all = t10.regress(ptw, 5, measure="ptw_exp", metro_fixed_effects=False, n_boot=500)
    t10_bal = t10.regress(
        ptw[ptw["metro"].isin(balanced_metros)],
        5,
        measure="ptw_exp",
        metro_fixed_effects=False,
        n_boot=500,
    )

    rows = [
        {
            "finding": "track 3: stretch predicts growth, 3y",
            "full": by_horizon[3]["beta_all"],
            "balanced": by_horizon[3]["beta_balanced"],
            "survives": by_horizon[3]["verdict_survives"],
        },
        {
            "finding": "track 3: stretch predicts growth, 10y",
            "full": by_horizon[10]["beta_all"],
            "balanced": by_horizon[10]["beta_balanced"],
            "survives": by_horizon[10]["verdict_survives"],
        },
        {
            "finding": "track 4: permit elasticity",
            "full": comp["track4"]["all"]["beta"],
            "balanced": comp["track4"]["balanced"]["beta"],
            "survives": comp["track4_sign_robust"],
        },
        {
            "finding": "track 5: permits vs rent growth (null)",
            "full": comp["track5"]["all"]["beta"],
            "balanced": comp["track5"]["balanced"]["beta"],
            "survives": comp["track5_null_robust"],
        },
        {
            "finding": "track 10: price-to-wage reversion, 5y",
            "full": t10_all["beta_per_log_point"],
            "balanced": t10_bal["beta_per_log_point"],
            "survives": bool(t10_bal["beta_ci_high"] < 0),
        },
    ]
    frame = pd.DataFrame(rows)
    return {
        "rows": frame.to_dict(orient="records"),
        "n_fragile": int((~frame["survives"]).sum()),
        "fragile": frame.loc[~frame["survives"], "finding"].tolist(),
        "conclusion": (
            "Two of five findings change verdict when the metro set is held "
            "fixed, and they change in opposite directions: track 3's three-year "
            "momentum disappears and track 5's null becomes a detectable effect. "
            "Both fragile findings sit at a three-to-five year horizon; every "
            "ten-year or decade-cohort result is unmoved."
        ),
    }
