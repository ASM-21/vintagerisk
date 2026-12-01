"""Track 8: does buying below 15x annual rent protect you through a crash?

This is the test tracks 2 and the synthesis said could not be run. Every
rent-dependent result in this repo describes 2015 onward, because ZORI begins
then, and the synthesis showed that the levels of those results are properties of
the period rather than of housing. The obvious objection was that nobody had
tried the rule in a period where prices fell.

:func:`vintagerisk.ingest.long_rent_series` closes that gap by splicing HUD
Fair Market Rents (2006-2014, rescaled to each metro's own 2015 ZORI level so
only FMR's growth rate is load-bearing) onto ZORI from 2015. That reaches the
2006 peak, the 2008 collapse, and the 2010-2012 trough.

THE QUESTION: for buyers in 2006-2010, did the price-to-rent multiple at purchase
predict the realized owner-minus-renter outcome, and did buying cheap relative to
rent actually protect anyone?

WHY THIS IS THE RIGHT TEST OF THE RULE. In the 2015 cohort essentially everyone
won, so the rule had nothing to discriminate. A cohort that bought into a
collapse is where a valuation rule either earns its reputation or loses it.

THE CAVEAT THAT WILL NOT GO AWAY. FMR growth cannot be validated against market
rent growth: the two series overlap in one year. If HUD's administrative rent
grew differently from market rent over 2006-2014, these outcomes are biased by
that difference, in a direction this panel cannot determine.
:func:`assumption_stress` re-runs everything under deliberately wrong FMR growth
to bound how much that would matter.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from scipy import stats

from .. import ingest
from .t02_rent_vs_buy import BuyRentAssumptions, heuristic_test, simulate_cohort

#: Purchase months spanning the bubble peak through the trough.
CRASH_COHORTS = ("2006-06-30", "2007-06-30", "2008-06-30", "2009-06-30", "2010-06-30")

#: Fixed holding period so cohorts are comparable rather than confounded by
#: buyers who happen to have held longer.
HOLD_MONTHS = 120


def _price_rent_frame(
    min_size_rank: int = 200, rent_series: pd.DataFrame | None = None
) -> pd.DataFrame:
    """Monthly price and spliced rent per metro, ready to simulate on.

    ``rent_series`` replaces the FMR-shaped history with another one carrying the
    same columns (track 12 passes an ACS-shaped series). ``rent_source`` values
    other than ``zori`` are treated as pre-2015 and are what the bias stresses.
    """
    panel = ingest.regular_panel()
    panel = panel[panel["size_rank"] <= min_size_rank]
    source = ingest.long_rent_series() if rent_series is None else rent_series
    rent = source[["region_id", "date", "rent", "rent_source"]]
    frame = panel[["region_id", "metro", "size_rank", "date", "median_price"]].merge(
        rent, on=["region_id", "date"], how="inner"
    )
    frame = frame.dropna(subset=["median_price", "rent"])
    frame = frame.assign(pre_2015=frame["rent_source"].ne("zori"))
    return frame.sort_values(["region_id", "date"])


def cohort_outcomes(
    start: str,
    hold_months: int = HOLD_MONTHS,
    assume: BuyRentAssumptions | None = None,
    rent_growth_bias: float = 0.0,
    rent_series: pd.DataFrame | None = None,
) -> pd.DataFrame:
    """Owner-vs-renter outcome per metro for a purchase at ``start``.

    ``rent_growth_bias`` adds an annual drift to the pre-2015 rent path only, so
    :func:`assumption_stress` can ask what happens if FMR growth was wrong.
    """
    assume = assume or BuyRentAssumptions()
    rates = ingest.mortgage_rates().set_index("date")["mortgage_rate"]
    start_ts = pd.Timestamp(start)
    rate = float(rates.loc[start_ts])
    frame = _price_rent_frame(rent_series=rent_series)

    out = simulate_cohort(
        frame,
        start_ts,
        rent_col="rent",
        assume=assume,
        mortgage_rate=rate,
        min_months=hold_months,
        max_months=hold_months,
        rent_growth_bias=rent_growth_bias,
        bias_mask_col="pre_2015",
    )
    out.attrs["mortgage_rate"] = rate
    out.attrs["start"] = start
    return out


def crash_table(
    assume: BuyRentAssumptions | None = None, rent_series: pd.DataFrame | None = None
) -> pd.DataFrame:
    """One row per crash-era cohort."""
    rows = []
    for start in CRASH_COHORTS:
        outcomes = cohort_outcomes(start, assume=assume, rent_series=rent_series)
        summary = heuristic_test(outcomes)
        rows.append(
            {
                "cohort": start[:7],
                "mortgage_rate": outcomes.attrs["mortgage_rate"],
                "n_metros": len(outcomes),
                "median_multiple_at_purchase": float(
                    outcomes["price_to_rent_at_purchase"].median()
                ),
                "median_price_drawdown": float(outcomes["price_drawdown"].median()),
                "owner_win_rate": summary["overall_win_rate"],
                "median_advantage_pct": float(outcomes["final_advantage_pct_of_price"].median()),
                "rho_multiple_vs_outcome": summary["spearman_rho"],
                "win_rate_below_15x": summary["win_rate_below"],
                "win_rate_at_or_above_15x": summary["win_rate_at_or_above"],
                "metros_ever_underwater": int((outcomes["months_underwater"] > 0).sum()),
            }
        )
    return pd.DataFrame(rows)


def rule_protection(start: str = "2006-06-30") -> dict:
    """Did buying cheap relative to rent actually cushion the peak cohort?

    Splits the worst cohort at the 15x threshold and compares not just who won
    but how deep the hole got, which is what "protection" would have to mean.
    """
    outcomes = cohort_outcomes(start)
    cheap = outcomes[outcomes["price_to_rent_at_purchase"] < 15.0]
    dear = outcomes[outcomes["price_to_rent_at_purchase"] >= 15.0]
    return {
        "cohort": start[:7],
        "n_below_15x": len(cheap),
        "n_at_or_above_15x": len(dear),
        "win_rate_below": float(cheap["owner_won"].mean()) if len(cheap) else np.nan,
        "win_rate_at_or_above": float(dear["owner_won"].mean()) if len(dear) else np.nan,
        "median_drawdown_below": float(cheap["price_drawdown"].median()) if len(cheap) else np.nan,
        "median_drawdown_at_or_above": float(dear["price_drawdown"].median())
        if len(dear)
        else np.nan,
        "median_advantage_below": float(cheap["final_advantage_pct_of_price"].median())
        if len(cheap)
        else np.nan,
        "median_advantage_at_or_above": float(dear["final_advantage_pct_of_price"].median())
        if len(dear)
        else np.nan,
        "drawdown_rho": float(
            stats.spearmanr(
                outcomes["price_to_rent_at_purchase"], outcomes["price_drawdown"]
            ).statistic
        ),
    }


def assumption_stress(start: str = "2006-06-30", biases=(-0.02, -0.01, 0.0, 0.01, 0.02)) -> pd.DataFrame:
    """Bound the FMR-growth assumption by deliberately breaking it.

    A bias of +2%/yr means the true pre-2015 market rent grew two points faster
    than FMR did. If the conclusion survives the full range, the untestable
    assumption is not carrying it.
    """
    rows = []
    for bias in biases:
        outcomes = cohort_outcomes(start, rent_growth_bias=bias)
        summary = heuristic_test(outcomes)
        rows.append(
            {
                "fmr_growth_bias": bias,
                "owner_win_rate": summary["overall_win_rate"],
                "rho_multiple_vs_outcome": summary["spearman_rho"],
                "median_advantage_pct": float(outcomes["final_advantage_pct_of_price"].median()),
            }
        )
    return pd.DataFrame(rows)


def run() -> dict:
    table = crash_table()
    stress = assumption_stress()
    protection = rule_protection()
    return {
        "hold_months": HOLD_MONTHS,
        "crash_cohorts": table.to_dict(orient="records"),
        "rule_protection_2006": protection,
        "assumption_stress_2006": stress.to_dict(orient="records"),
        "win_rate_range": [
            float(table["owner_win_rate"].min()),
            float(table["owner_win_rate"].max()),
        ],
        "rho_range": [
            float(table["rho_multiple_vs_outcome"].min()),
            float(table["rho_multiple_vs_outcome"].max()),
        ],
        "stress_flips_conclusion": bool(
            (stress["owner_win_rate"] > 0.5).any() and (stress["owner_win_rate"] <= 0.5).any()
        ),
        "caveat": "pre-2015 rents are FMR growth anchored to 2015 ZORI levels; "
        "FMR growth cannot be validated against market rent growth with reachable data",
    }
