"""Track 12: the two untested assumptions, tested against ACS 1-year metro series.

Two results in this repo rest on a series that could not be checked against
anything, and the ROADMAP named both as the gaps most likely to change a
conclusion:

  TRACK 8 assumes HUD Fair Market Rent GROWTH tracks market rent growth over
  2006-2015. FMR overlaps ZORI in one year, so the assumption was bounded by a
  uniform +/-2pp/yr stress rather than tested.

  TRACK 10's null (local pay adds ~0.02 of R-squared to price-level reversion)
  uses QCEW mean pay per worker. Track 10 proved the null is invariant to any
  metro-specific LEVEL error in the denominator, so only a denominator whose
  GROWTH differs from QCEW's metro by metro could overturn it. Median household
  income is the obvious candidate.

The ACS 1-year tables B25064 (median gross rent) and B19013 (median household
income), by CBSA for every vintage 2009-2023, supply both. This track uses
them in that order, and treats ACS as a yardstick only after measuring how good
a yardstick it is.

THE BRIDGE DESIGN. ACS rent overlaps ZORI for 2015-2023 and FMR for 2009-2015.
So ACS's own agreement with market rent growth is measured first on the years
where a market index exists (:func:`acs_vs_zori_growth`), and FMR is then
judged against ACS on the years where it was used (:func:`fmr_vs_acs_growth`).
That makes "FMR agrees with ACS less well than ZORI does" a comparable
statement rather than a bare correlation.

WHAT ACS IS NOT. Gross rent includes utilities and covers sitting tenants, so
it moves more slowly than asking rents, and 1-year estimates carry sampling
error that is largest in year-on-year changes. Agreement with ACS is therefore
a lower bound on agreement with market rent, not a measure of it. And HUD has
built FMR base rents from ACS data since the early 2010s, so FMR and ACS are
not fully independent: agreement can be partly shared construction, which
makes DISagreement the more informative direction.

EVERY CLAIM HERE HAS AN ADVERSARY. The FMR-ACS correlations are compared with
a within-year permutation placebo, the denominator swap is compared with a
scrambled-identity swap that shows the test could have moved the result, and
track 8's cohorts are re-run end to end on an ACS-shaped rent history rather
than argued about.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from .. import ingest
from .. import panelmath as pm
from . import t08_crash_cohorts as t08
from . import t10_price_to_wage as t10

#: First ACS 1-year vintage, and the year FMR and ACS shapes are chain-linked.
ANCHOR_YEAR = 2009
#: Last FMR vintage. FMR-vs-ACS growth is measured over ANCHOR_YEAR..FMR_END.
FMR_END = 2015
#: FMR year t is compared with ACS year t - lag.
LAGS = (0, 1, 2, 3)
#: Window where ACS is benchmarked against ZORI. Stops before 2020 so the
#: missing ACS year and the pandemic rent shock stay out of the yardstick.
ZORI_WINDOW = (2015, 2019)
#: Track 8 bounded the FMR assumption with a uniform +/-2pp/yr bias. A metro-
#: specific error of that width drawn uniformly has this standard deviation.
TRACK8_STRESS_BOUND = 0.02
TRACK10_DRIFT_SD = 0.04 / np.sqrt(12.0)
N_PERMUTATIONS = 500
SEED = 20261201


# ------------------------------------------------------------------ inputs


def acs_wide(column: str) -> pd.DataFrame:
    """CBSA x year table of one ACS 1-year column."""
    return ingest.acs_annual().pivot(index="cbsa", columns="year", values=column)


def fmr_wide() -> pd.DataFrame:
    return ingest.fmr_metro().pivot(index="cbsa", columns="year", values="fmr_2br")


def zori_annual_wide() -> pd.DataFrame:
    """CBSA x year mean ZORI, using only years with all twelve months observed.

    A metro whose ZORI starts mid-2015 would otherwise get a partial-year 2015
    mean and a spurious first-year growth rate.
    """
    panel = ingest.regular_panel().dropna(subset=["median_rent"])
    panel = panel.assign(year=panel["date"].dt.year)
    annual = panel.groupby(["region_id", "year"])["median_rent"].agg(["mean", "size"])
    annual = annual[annual["size"] == 12].reset_index()
    xw = ingest.crosswalk()[["region_id", "cbsa"]]
    annual = annual.merge(xw, on="region_id")
    # One CBSA can carry two Zillow regions only through a crosswalk error, and
    # averaging them would hide it; keep the first and let coverage report it.
    annual = annual.drop_duplicates(subset=["cbsa", "year"])
    return annual.pivot(index="cbsa", columns="year", values="mean")


def _annualized(wide: pd.DataFrame, start: int, end: int) -> pd.Series:
    return np.log(wide[end] / wide[start]) / (end - start)


def _gap_summary(gap: pd.Series) -> dict:
    return {
        "mean": float(gap.mean()),
        "sd": float(gap.std()),
        "p10": float(gap.quantile(0.10)),
        "p90": float(gap.quantile(0.90)),
        "share_beyond_2pp": float((gap.abs() > TRACK8_STRESS_BOUND).mean()),
    }


def _within_year_corr(frame: pd.DataFrame, a: str, b: str) -> float:
    centred = frame.groupby("year")[[a, b]].transform(lambda s: s - s.mean())
    return float(centred[a].corr(centred[b]))


def _annual_growth_pairs(left: pd.DataFrame, right: pd.DataFrame, years, lag: int) -> pd.DataFrame:
    """Stack year-on-year log growth of ``left`` in year t against ``right`` in t - lag."""
    rows = []
    for year in years:
        r_year = year - lag
        if any(y not in right.columns for y in (r_year, r_year - 1)):
            continue
        if any(y not in left.columns for y in (year, year - 1)):
            continue
        pair = pd.concat(
            [np.log(left[year] / left[year - 1]), np.log(right[r_year] / right[r_year - 1])],
            axis=1,
            keys=["left", "right"],
        ).dropna()
        rows.append(pair.assign(year=year))
    return pd.concat(rows) if rows else pd.DataFrame(columns=["left", "right", "year"])


# ------------------------------------------------------------------ rent: yardstick first


def acs_vs_zori_growth(window: tuple[int, int] = ZORI_WINDOW) -> dict:
    """How well does ACS gross-rent growth track a market rent index at all?

    This is the ceiling FMR is later compared against. If ACS barely tracked
    ZORI where both exist, a weak FMR-ACS agreement would say nothing about FMR.
    """
    acs = acs_wide("acs1_gross_rent")
    zori = zori_annual_wide()
    start, end = window
    both = pd.concat(
        [_annualized(acs, start, end), _annualized(zori, start, end)],
        axis=1,
        keys=["acs", "zori"],
    ).dropna()
    annual = _annual_growth_pairs(zori, acs, range(start + 1, end + 1), lag=0)
    return {
        "window": f"{start}-{end}",
        "n_metros": int(len(both)),
        "cumulative_growth_corr": float(both["acs"].corr(both["zori"])),
        "cumulative_growth_rank_corr": float(both["acs"].corr(both["zori"], method="spearman")),
        "mean_acs_growth": float(both["acs"].mean()),
        "mean_zori_growth": float(both["zori"].mean()),
        "annual_within_year_corr": _within_year_corr(annual, "left", "right"),
        "n_annual_pairs": int(len(annual)),
    }


def fmr_vs_acs_growth(lags=LAGS) -> dict:
    """Does FMR growth track a second rent series over the years track 8 used it?

    Cumulative growth is compared over 2009-2015 with no lag, which is how
    track 8 uses FMR. Annual growth is compared at several lags because HUD
    builds FMR from survey data that is already a few years old when a fiscal
    year's FMR is published; if FMR year t is really a rent from t - k, the
    within-year correlation should peak at k rather than at zero.
    """
    acs = acs_wide("acs1_gross_rent")
    fmr = fmr_wide()
    both = pd.concat(
        [_annualized(fmr, ANCHOR_YEAR, FMR_END), _annualized(acs, ANCHOR_YEAR, FMR_END)],
        axis=1,
        keys=["fmr", "acs"],
    ).dropna()
    gap = both["acs"] - both["fmr"]

    by_lag = []
    for lag in lags:
        pairs = _annual_growth_pairs(fmr, acs, range(ANCHOR_YEAR + 1, FMR_END + 1), lag)
        by_lag.append(
            {
                "lag_years": lag,
                "n_pairs": int(len(pairs)),
                "within_year_corr": _within_year_corr(pairs, "left", "right")
                if len(pairs)
                else np.nan,
            }
        )
    lag_frame = pd.DataFrame(by_lag)
    best = lag_frame.loc[lag_frame["within_year_corr"].idxmax()]
    return {
        "window": f"{ANCHOR_YEAR}-{FMR_END}",
        "n_metros": int(len(both)),
        "cumulative_growth_corr": float(both["fmr"].corr(both["acs"])),
        "cumulative_growth_rank_corr": float(both["fmr"].corr(both["acs"], method="spearman")),
        "mean_fmr_growth": float(both["fmr"].mean()),
        "mean_acs_growth": float(both["acs"].mean()),
        "acs_minus_fmr_growth": _gap_summary(gap),
        "annual_by_lag": lag_frame.to_dict(orient="records"),
        "best_lag_years": int(best["lag_years"]),
        "best_lag_corr": float(best["within_year_corr"]),
        "contemporaneous_annual_corr": float(
            lag_frame.loc[lag_frame["lag_years"] == 0, "within_year_corr"].iloc[0]
        ),
    }


def permutation_placebo(n_perm: int = N_PERMUTATIONS, seed: int = SEED) -> dict:
    """Would the FMR-ACS agreement appear if ACS were assigned to the wrong metros?

    ACS growth is shuffled across metros (within year for the annual test), which
    keeps every national movement and the full dispersion but destroys metro
    identity. An observed correlation inside the shuffled distribution means FMR
    and ACS share nothing metro-specific.
    """
    rng = np.random.default_rng(seed)
    acs = acs_wide("acs1_gross_rent")
    fmr = fmr_wide()
    cum = pd.concat(
        [_annualized(fmr, ANCHOR_YEAR, FMR_END), _annualized(acs, ANCHOR_YEAR, FMR_END)],
        axis=1,
        keys=["fmr", "acs"],
    ).dropna()
    observed_cum = float(cum["fmr"].corr(cum["acs"]))

    lag_stats = fmr_vs_acs_growth()
    lag = lag_stats["best_lag_years"]
    pairs = _annual_growth_pairs(fmr, acs, range(ANCHOR_YEAR + 1, FMR_END + 1), lag)
    centred = pairs.groupby("year")[["left", "right"]].transform(lambda s: s - s.mean())
    centred["year"] = pairs["year"].to_numpy()
    observed_annual = float(centred["left"].corr(centred["right"]))

    null_cum = np.empty(n_perm)
    null_annual = np.empty(n_perm)
    fmr_g, acs_g = cum["fmr"].to_numpy(), cum["acs"].to_numpy()
    for i in range(n_perm):
        null_cum[i] = np.corrcoef(fmr_g, rng.permutation(acs_g))[0, 1]
        shuffled = centred.groupby("year")["right"].transform(lambda s: rng.permutation(s.to_numpy()))
        null_annual[i] = np.corrcoef(centred["left"], shuffled)[0, 1]
    return {
        "n_permutations": n_perm,
        "cumulative": {
            "observed": observed_cum,
            "null_p975": float(np.quantile(null_cum, 0.975)),
            "p_value": float((np.sum(null_cum >= observed_cum) + 1) / (n_perm + 1)),
        },
        "annual_at_best_lag": {
            "lag_years": lag,
            "observed": observed_annual,
            "null_p975": float(np.quantile(null_annual, 0.975)),
            "p_value": float((np.sum(null_annual >= observed_annual) + 1) / (n_perm + 1)),
        },
    }


# ------------------------------------------------------------------ rent: re-run track 8


def acs_shaped_rent_series() -> pd.DataFrame:
    """Track 8's rent history with ACS supplying the shape wherever ACS exists.

    FMR before 2009 (ACS 1-year does not reach further back), chain-linked at
    2009 to ACS growth, then anchored to each metro's own ZORI level at its
    splice month exactly as the FMR-only history is. Only the 2009-2015 shape
    differs between the two histories, so any change in track 8's cohorts is
    attributable to that and nothing else.
    """
    acs = ingest.acs_annual()[["cbsa", "year", "acs1_gross_rent"]].dropna()
    fmr = ingest.fmr_metro()[["cbsa", "year", "fmr_2br"]]
    link = fmr[fmr["year"] == ANCHOR_YEAR].set_index("cbsa")["fmr_2br"]
    base = acs[acs["year"] == ANCHOR_YEAR].set_index("cbsa")["acs1_gross_rent"]
    keep = link.index.intersection(base.index)

    early = fmr[(fmr["year"] < ANCHOR_YEAR) & fmr["cbsa"].isin(keep)].rename(columns={"fmr_2br": "shape"})
    late = acs[(acs["year"] >= ANCHOR_YEAR) & (acs["year"] <= FMR_END + 1) & acs["cbsa"].isin(keep)]
    late = late.assign(shape=late["acs1_gross_rent"] * late["cbsa"].map(link) / late["cbsa"].map(base))
    annual = pd.concat([early[["cbsa", "year", "shape"]], late[["cbsa", "year", "shape"]]])
    return ingest.anchored_rent_history(annual, "acs_anchored")


def _common_metros(*series: pd.DataFrame) -> set:
    sets = [set(s.loc[s["rent_source"] != "zori", "region_id"]) for s in series]
    return set.intersection(*sets)


def cohort_comparison() -> dict:
    """Track 8's five crash cohorts on FMR-shaped vs ACS-shaped rent, same metros."""
    fmr_series = ingest.long_rent_series()
    acs_series = acs_shaped_rent_series()
    common = _common_metros(fmr_series, acs_series)
    fmr_series = fmr_series[fmr_series["region_id"].isin(common)]
    acs_series = acs_series[acs_series["region_id"].isin(common)]

    fmr_table = t08.crash_table(rent_series=fmr_series).set_index("cohort")
    acs_table = t08.crash_table(rent_series=acs_series).set_index("cohort")
    cols = [
        "n_metros",
        "owner_win_rate",
        "rho_multiple_vs_outcome",
        "win_rate_below_15x",
        "win_rate_at_or_above_15x",
        "median_advantage_pct",
    ]
    rows = []
    for cohort in fmr_table.index:
        row = {"cohort": cohort}
        for col in cols:
            row[f"{col}_fmr"] = fmr_table.loc[cohort, col]
            row[f"{col}_acs"] = acs_table.loc[cohort, col]
        row["discrimination_gap_fmr"] = (
            fmr_table.loc[cohort, "win_rate_below_15x"] - fmr_table.loc[cohort, "win_rate_at_or_above_15x"]
        )
        row["discrimination_gap_acs"] = (
            acs_table.loc[cohort, "win_rate_below_15x"] - acs_table.loc[cohort, "win_rate_at_or_above_15x"]
        )
        rows.append(row)
    frame = pd.DataFrame(rows)
    win_shift = (frame["owner_win_rate_acs"] - frame["owner_win_rate_fmr"]).abs()
    rho_shift = (frame["rho_multiple_vs_outcome_acs"] - frame["rho_multiple_vs_outcome_fmr"]).abs()
    gap_shift = (frame["discrimination_gap_acs"] - frame["discrimination_gap_fmr"]).abs()
    return {
        "n_common_metros": len(common),
        "rows": frame.to_dict(orient="records"),
        "max_win_rate_shift": float(win_shift.max()),
        "max_rho_shift": float(rho_shift.max()),
        "max_discrimination_gap_shift": float(gap_shift.max()),
        "any_majority_flip": bool(
            ((frame["owner_win_rate_fmr"] > 0.5) != (frame["owner_win_rate_acs"] > 0.5)).any()
        ),
        "rule_still_discriminates_everywhere": bool((frame["discrimination_gap_acs"] > 0).all()),
    }


def metro_specific_stress(start: str = "2006-06-30") -> dict:
    """Track 8's 2006 cohort with each metro's own measured FMR error applied.

    Track 8's stress biased every metro by the SAME amount, which cannot reorder
    metros and so could never threaten the rank correlation the rule is judged
    on. Here each metro's pre-2015 rent is corrected by its own measured
    ACS-minus-FMR growth gap over 2009-2015, extrapolated back to 2006. That
    extrapolation is an assumption, stated as such: it asks what happens if the
    metro-specific error ACS reveals had also been present in 2006-2009.
    """
    fmr = fmr_wide()
    acs = acs_wide("acs1_gross_rent")
    gap = (_annualized(acs, ANCHOR_YEAR, FMR_END) - _annualized(fmr, ANCHOR_YEAR, FMR_END)).dropna()
    xw = ingest.crosswalk()[["region_id", "cbsa"]]
    gap_by_region = xw.assign(gap=xw["cbsa"].map(gap)).dropna().set_index("region_id")["gap"]

    base = ingest.long_rent_series()
    base = base[base["region_id"].isin(gap_by_region.index)]
    splice = base[base["rent_source"] == "zori"].groupby("region_id")["date"].min()
    years_before = (base["region_id"].map(splice) - base["date"]).dt.days / 365.25
    pre = base["rent_source"] != "zori"
    # True rent grew `gap` faster than FMR, so walking back from the anchor it
    # was lower by exp(-gap * years).
    factor = np.exp(-base["region_id"].map(gap_by_region) * years_before.clip(lower=0))
    adjusted = base.assign(rent=np.where(pre, base["rent"] * factor, base["rent"]))

    def summary(series: pd.DataFrame) -> dict:
        out = t08.cohort_outcomes(start, rent_series=series)
        stats = t08.heuristic_test(out)
        return {
            "n_metros": int(len(out)),
            "owner_win_rate": stats["overall_win_rate"],
            "rho_multiple_vs_outcome": stats["spearman_rho"],
            "win_rate_below_15x": stats["win_rate_below"],
            "win_rate_at_or_above_15x": stats["win_rate_at_or_above"],
        }

    as_published = summary(base)
    corrected = summary(adjusted)
    return {
        "cohort": start[:7],
        "gap_sd": float(gap.std()),
        "as_published": as_published,
        "metro_specific_correction": corrected,
        "rho_shift": abs(corrected["rho_multiple_vs_outcome"] - as_published["rho_multiple_vs_outcome"]),
        "win_rate_shift": abs(corrected["owner_win_rate"] - as_published["owner_win_rate"]),
        "assumption": "each metro's 2009-2015 ACS-minus-FMR growth gap is extrapolated to 2006-2009",
    }


# ------------------------------------------------------------------ income: track 10's denominator


def income_growth_gap() -> dict:
    """How differently do QCEW mean pay and ACS median household income grow?

    Track 10's prose assumed mean pay per worker grows faster than the median
    household's income. This measures it, metro by metro, before and including
    the pandemic composition years.
    """
    acs = acs_wide("acs1_household_income")
    qcew = ingest.qcew_metro().pivot(index="cbsa", columns="year", values="avg_annual_wage")
    windows = []
    for end in (2019, 2021):
        both = pd.concat(
            [_annualized(qcew, ANCHOR_YEAR, end), _annualized(acs, ANCHOR_YEAR, end)],
            axis=1,
            keys=["qcew", "acs"],
        ).dropna()
        gap = both["qcew"] - both["acs"]
        windows.append(
            {
                "window": f"{ANCHOR_YEAR}-{end}",
                "n_metros": int(len(both)),
                "mean_qcew_growth": float(both["qcew"].mean()),
                "mean_acs_income_growth": float(both["acs"].mean()),
                "growth_corr": float(both["qcew"].corr(both["acs"])),
                "qcew_minus_acs": _gap_summary(gap),
            }
        )
    pre = windows[0]
    return {
        "windows": windows,
        "qcew_grew_faster_pre_pandemic": bool(pre["qcew_minus_acs"]["mean"] > 0),
        "metro_gap_sd_pre_pandemic": pre["qcew_minus_acs"]["sd"],
        "track10_stress_sd": float(TRACK10_DRIFT_SD),
    }


def _bridged_income_index() -> pd.DataFrame:
    """ACS median household income relative to 2009, with 2020 bridged.

    2020 has no 1-year release; it is filled with the geometric mean of 2019 and
    2021 for metros that have both, and left missing otherwise. Only the
    regression below uses the bridge; every growth statistic above skips 2020.
    """
    wide = acs_wide("acs1_household_income")
    if 2020 not in wide.columns:
        wide[2020] = np.sqrt(wide[2019] * wide[2021])
    wide = wide.sort_index(axis=1)
    index = wide.div(wide[ANCHOR_YEAR], axis=0)
    out = index.stack().rename("acs_income_index").reset_index()
    return out.rename(columns={out.columns[1]: "year"})


def denominator_panel() -> pd.DataFrame:
    """Track 10's panel with a second denominator: QCEW to 2009, ACS growth after.

    Track 10 showed metro-specific LEVELS in the denominator cannot matter, so
    the level at the link year is irrelevant by construction. What changes is
    the post-2009 growth path, which becomes median household income instead of
    mean pay per worker: exactly the growth-rate objection track 10 said could
    overturn its null. Both deviations use the full 2000+ history, so the
    comparison with track 10's headline is like for like.
    """
    frame = t10.price_to_wage_panel().merge(_bridged_income_index(), on=["cbsa", "year"], how="left")
    linked = frame[frame["year"] == ANCHOR_YEAR].dropna(subset=["acs_income_index"])
    link = linked.set_index("region_id")["avg_annual_wage"]
    frame = frame[frame["region_id"].isin(link.index)].copy()
    frame["income_denominator"] = np.where(
        frame["year"] <= ANCHOR_YEAR,
        frame["avg_annual_wage"],
        frame["region_id"].map(link) * frame["acs_income_index"],
    )
    frame = frame.dropna(subset=["income_denominator"])
    # Price and denominator are both nominal, so the ratio is the real ratio.
    frame["log_pti"] = np.log(frame["median_price"] / frame["income_denominator"])
    frame["log_price"] = np.log(frame["real_price"])
    for col in ("log_ptw", "log_pti", "log_price"):
        frame[f"{col}_exp"] = t10.expanding_deviation(frame, col)
    return frame.reset_index(drop=True)


def denominator_swap(frame: pd.DataFrame | None = None, n_boot: int = 400) -> dict:
    """Does swapping in median household income growth revive the denominator?"""
    frame = denominator_panel() if frame is None else frame
    rows = []
    for horizon in t10.HORIZONS:
        sample = frame.dropna(subset=["log_ptw_exp", "log_pti_exp", "log_price_exp", f"fwd_{horizon}y"])
        fits = {
            name: t10.regress(sample, horizon, measure=col, metro_fixed_effects=False, n_boot=n_boot)
            for name, col in (("qcew", "log_ptw_exp"), ("acs", "log_pti_exp"), ("price", "log_price_exp"))
        }
        rows.append(
            {
                "horizon_years": horizon,
                "n_observations": fits["qcew"]["n_observations"],
                "n_metros": fits["qcew"]["n_metros"],
                "beta_qcew": fits["qcew"]["beta_per_log_point"],
                "beta_acs": fits["acs"]["beta_per_log_point"],
                "beta_acs_ci": [fits["acs"]["beta_ci_low"], fits["acs"]["beta_ci_high"]],
                "beta_price_only": fits["price"]["beta_per_log_point"],
                "r2_qcew": fits["qcew"]["r_squared"],
                "r2_acs": fits["acs"]["r_squared"],
                "r2_price_only": fits["price"]["r_squared"],
                "r2_gain_qcew": fits["qcew"]["r_squared"] - fits["price"]["r_squared"],
                "r2_gain_acs": fits["acs"]["r_squared"] - fits["price"]["r_squared"],
                "beta_shift": abs(fits["acs"]["beta_per_log_point"] - fits["qcew"]["beta_per_log_point"]),
            }
        )
    out = pd.DataFrame(rows)
    return {
        "rows": out.to_dict(orient="records"),
        "max_beta_shift": float(out["beta_shift"].max()),
        "max_r2_gain_acs": float(out["r2_gain_acs"].max()),
        "null_survives": bool((out["r2_gain_acs"] < 0.05).all()),
    }


def swap_power_check(frame: pd.DataFrame | None = None, n_perm: int = 100, seed: int = SEED) -> dict:
    """Could the swap have moved the result at all?

    If the ACS-linked denominator were nearly identical to QCEW, "the null
    survives" would be vacuous. So each metro's post-2009 ACS growth path is
    reassigned to a different metro (same national trend and dispersion, wrong
    identity) and the 5-year slope re-estimated. The real swap's shift is then
    compared with the shifts a denominator of the same growth dispersion but no
    connection to the metro produces.
    """
    frame = denominator_panel() if frame is None else frame
    horizon = 5
    rng = np.random.default_rng(seed)
    col = f"fwd_{horizon}y"

    def slope(f: pd.DataFrame, measure: str) -> float:
        s = f.dropna(subset=[measure, col])
        return pm.simple_slope(s[measure].to_numpy(), s[col].to_numpy())

    base = slope(frame, "log_ptw_exp")
    real = slope(frame, "log_pti_exp")
    post = frame["year"] > ANCHOR_YEAR
    # Each metro's post-link log gap between the ACS-linked denominator and QCEW.
    rel = frame.loc[post, ["region_id", "year"]].assign(
        rel=np.log(frame.loc[post, "income_denominator"] / frame.loc[post, "avg_annual_wage"])
    )
    keyed = rel.set_index(["region_id", "year"])["rel"]
    metros = np.array(sorted(rel["region_id"].unique()))
    shifts = np.empty(n_perm)
    for i in range(n_perm):
        donor = pd.Series(rng.permutation(metros), index=metros)
        donor_keys = pd.MultiIndex.from_arrays(
            [frame["region_id"].map(donor).to_numpy(), frame["year"].to_numpy()]
        )
        donor_rel = pd.Series(keyed.reindex(donor_keys).to_numpy(), index=frame.index)
        donor_rel = donor_rel.where(post, 0.0)
        scrambled = frame.assign(log_pti=frame["log_ptw"] - donor_rel)
        scrambled["log_pti_exp"] = t10.expanding_deviation(scrambled, "log_pti")
        shifts[i] = abs(slope(scrambled, "log_pti_exp") - base)
    real_shift = abs(real - base)
    return {
        "horizon_years": horizon,
        "baseline_beta": base,
        "real_swap_shift": real_shift,
        "scrambled_shift_median": float(np.median(shifts)),
        "scrambled_shift_p90": float(np.quantile(shifts, 0.90)),
        "share_scrambled_moving_more": float((shifts > real_shift).mean()),
        "n_permutations": n_perm,
    }


def run() -> dict:
    frame = denominator_panel()
    return {
        "sources": "ACS 1-year B25064 (median gross rent) and B19013 (median household income), CBSA, 2009-2023 (no 2020)",
        "acs_coverage": {
            "n_cbsa": int(ingest.acs_annual()["cbsa"].nunique()),
            "years": sorted(int(y) for y in ingest.acs_annual()["year"].unique()),
        },
        "acs_vs_zori": acs_vs_zori_growth(),
        "fmr_vs_acs": fmr_vs_acs_growth(),
        "placebo": permutation_placebo(),
        "track8_rerun": cohort_comparison(),
        "track8_metro_specific_stress": metro_specific_stress(),
        "income_growth_gap": income_growth_gap(),
        "denominator_swap": denominator_swap(frame),
        "swap_power_check": swap_power_check(frame),
        "caveat": "ACS gross rent covers sitting tenants and includes utilities, and "
        "HUD builds FMR partly from ACS data; ACS is a second series, not market rent",
    }
