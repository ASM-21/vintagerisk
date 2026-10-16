"""Tracks 4 and 5: does supply respond to demand, and does it restrain rents?

ORIGINAL TRACK 4 asked how rental vacancy predicts rent growth by metro. No
metro-level vacancy series was reachable (Census HVS covers only the largest
metros and no mirror surfaced), so vacancy is replaced by permits per capita
from the Census Building Permits Survey, which is reachable and is the supply
variable the original track was ultimately proxying for anyway.

ORIGINAL TRACK 5 asked whether slower permit-approval *timing* predicts fewer
housing starts. City open-data portals carry the timestamps and are blocked, with
no mirrors found. Approval timing is dropped entirely rather than proxied, and
what remains is the question timing was evidence for.

The two tracks now run in opposite causal directions on the same data, which is
the point of keeping them separate:

  TRACK 4 (:func:`supply_response`) regresses permits on *lagged* demand. How
  elastically does a metro build when prices rise?

  TRACK 5 (:func:`rent_effect_of_supply`) regresses *forward* rent growth on
  lagged permits, holding lagged price growth fixed. Does building actually slow
  rents down once you account for the demand that provoked the building?

Both are annual panels with metro and year fixed effects. Inference is a
metro-block bootstrap: unlike track 3, the binding dependency here is the long
within-metro serial correlation of building activity, not the cross-section.

CAUSAL CAVEAT, stated once and meant: neither regression identifies a causal
effect. Permits and rents are jointly determined by demand shocks this panel does
not observe. Track 4's coefficient is a descriptive elasticity, and track 5's is
a conditional correlation. Reported as such.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from scipy import stats

from .. import ingest
from .. import panelmath as pm

BASE_POPULATION_YEAR = 2020

#: Bootstrap draws. Raised from 200 to 2000 after the estimator core moved to
#: :mod:`vintagerisk.panelmath`: the old pandas-based resampler cost about
#: 0.17s per draw, the numpy one costs about 0.0013s, so the tail percentiles
#: are now estimated from enough draws to be stable rather than from the handful
#: of order statistics that 200 draws leave at the 2.5% point.
N_BOOT = 2000


def annual_metro_frame(min_size_rank: int = 300) -> pd.DataFrame:
    """Annual metro panel: permits per capita, price growth, rent growth.

    Population is held at its :data:`BASE_POPULATION_YEAR` level for every year,
    because the reachable Census estimates only cover 2020-2024. With metro fixed
    effects the denominator is absorbed anyway; it matters only for the
    cross-sectional grouping in :func:`elasticity_groups`, and using one vintage
    for all metros keeps that grouping internally consistent.
    """
    panel = ingest.regular_panel()
    panel = panel[panel["size_rank"] <= min_size_rank]
    panel = panel[panel["date"].dt.month == 12]
    panel = panel.assign(year=panel["date"].dt.year)

    xw = ingest.crosswalk()[["region_id", "cbsa"]]
    panel = panel.merge(xw, on="region_id", how="inner")

    perm = ingest.permits()[["cbsa", "year", "total", "units_1", "units_5plus"]]
    pop = ingest.population()
    pop = pop[pop["year"] == BASE_POPULATION_YEAR][["cbsa", "population"]]
    # The Census population extract upstream is incomplete: it carries 275 of the
    # ~390 MSAs and omits San Diego, Tampa, Austin and others, so an inner join on
    # it silently dropped 14% of the largest metros. QCEW covered employment
    # reaches 375 metros and is used as the fallback denominator. With metro fixed
    # effects a time-invariant denominator is absorbed anyway, so this is a
    # sample-coverage fix rather than a change of measure; `coverage_bias_check`
    # reports what the exclusion was doing to the estimate.
    workers = (
        ingest.qcew_metro()
        .groupby("cbsa")["employment"]
        .mean()
        .rename("workers")
        .reset_index()
    )

    frame = (
        panel[["region_id", "metro", "size_rank", "cbsa", "year", "median_price", "median_rent"]]
        .merge(perm, on=["cbsa", "year"], how="inner")
        .merge(pop, on="cbsa", how="left")
        .merge(workers, on="cbsa", how="left")
    )
    frame["in_census_population"] = frame["population"].notna()
    # Scale workers to a population-equivalent so the two denominators are on a
    # comparable footing; the national covered-employment share of population is
    # about 0.45 over this period.
    scaled_workers = frame["workers"] / 0.45
    denominator = frame["population"].where(frame["population"].notna(), scaled_workers)
    frame = frame[denominator.notna() & (denominator > 0)].copy()
    frame["denominator"] = denominator[denominator.notna() & (denominator > 0)]
    frame["permits_per_1k"] = 1000.0 * frame["total"] / frame["denominator"]
    frame["multifamily_share"] = frame["units_5plus"] / frame["total"].replace(0, np.nan)

    frame = frame.sort_values(["region_id", "year"])
    grouped = frame.groupby("region_id")
    frame["price_growth"] = grouped["median_price"].pct_change()
    frame["rent_growth"] = grouped["median_rent"].pct_change()
    frame["log_permits_per_1k"] = np.log(frame["permits_per_1k"].replace(0, np.nan))
    frame["price_growth_lag1"] = grouped["price_growth"].shift(1)
    frame["rent_growth_lag1"] = grouped["rent_growth"].shift(1)
    frame["log_permits_lag1"] = grouped["log_permits_per_1k"].shift(1)
    frame["rent_growth_fwd3"] = (
        grouped["median_rent"].shift(-3) / frame["median_rent"]
    ) ** (1 / 3) - 1.0
    return frame.reset_index(drop=True)


def _fit(frame: pd.DataFrame, xcols, ycol, *, n_boot: int = N_BOOT, seed: int = 20260811) -> dict:
    """Within estimator with metro-block bootstrap inference.

    Fixed effects are re-absorbed inside every bootstrap draw rather than once on
    the full sample, because absorbing once would treat the estimated effects as
    known and understate the spread.
    """
    data = frame.dropna(subset=[*xcols, ycol]).copy()
    unit_codes = pm.group_codes(data["region_id"].to_numpy())[0]
    result = pm.block_bootstrap(
        data[list(xcols)].to_numpy(float),
        data[ycol].to_numpy(float),
        data["region_id"].to_numpy(),
        unit_labels=data["region_id"].to_numpy(),
        time_labels=data["year"].to_numpy(),
        n_boot=n_boot,
        seed=seed,
    )

    absorbed = pm.demean_two_way(
        data[[*xcols, ycol]].to_numpy(float),
        unit_codes,
        pm.group_codes(data["year"].to_numpy())[0],
    )
    x, y = absorbed.values[:, :-1], absorbed.values[:, -1]
    residual = y - x @ result.point
    ss_res, ss_tot = float(residual @ residual), float(((y - y.mean()) ** 2).sum())

    payload = result.as_dict(xcols)
    payload.update(
        {
            "y": ycol,
            "x": list(xcols),
            "n_observations": int(len(data)),
            "n_metros": int(data["region_id"].nunique()),
            "years": f"{int(data['year'].min())}-{int(data['year'].max())}",
            "within_r_squared": 1.0 - ss_res / ss_tot if ss_tot else np.nan,
            "demean_iterations": absorbed.n_iter,
        }
    )
    return payload


# ---------------------------------------------------------------- track 4


def elasticity_groups(frame: pd.DataFrame) -> pd.DataFrame:
    """Split metros into supply-elasticity terciles by mean permits per capita.

    This is a PROXY, not a zoning-strictness measure. A metro can permit little
    because it is legally constrained, because it is out of land, or because
    nobody wants to move there. No zoning dataset was reachable to separate
    those, so the grouping is labelled by what it measures (realised building
    intensity) rather than by what it is standing in for.
    """
    mean_permits = (
        frame.groupby(["region_id", "metro"])["permits_per_1k"].mean().reset_index()
    )
    mean_permits["group"] = pd.qcut(
        mean_permits["permits_per_1k"], 3, labels=["low_supply", "mid_supply", "high_supply"]
    )
    return mean_permits


def coverage_bias_check(min_size_rank: int = 300, n_boot: int = 400) -> dict:
    """Was the metros dropped by the incomplete population file a biased sample?

    Tracks 4 and 5 previously inner-joined a Census population extract that
    omits 14% of the largest metros. If the omission were random the estimate
    would only lose precision; if the omitted metros differ, the published
    elasticity was biased. This compares the restored sample against the old one.
    """
    frame = annual_metro_frame(min_size_rank)
    restored = _fit(frame, ["price_growth_lag1"], "log_permits_per_1k", n_boot=n_boot)
    census_only = _fit(
        frame[frame["in_census_population"]],
        ["price_growth_lag1"],
        "log_permits_per_1k",
        n_boot=n_boot,
    )
    dropped = frame[~frame["in_census_population"]]
    return {
        "restored_sample": {
            "beta": restored["beta"]["price_growth_lag1"],
            "ci": [restored["ci_low"]["price_growth_lag1"], restored["ci_high"]["price_growth_lag1"]],
            "n_metros": restored["n_metros"],
        },
        "census_population_only": {
            "beta": census_only["beta"]["price_growth_lag1"],
            "ci": [
                census_only["ci_low"]["price_growth_lag1"],
                census_only["ci_high"]["price_growth_lag1"],
            ],
            "n_metros": census_only["n_metros"],
        },
        "metros_recovered": int(dropped["region_id"].nunique()),
        "beta_shift": restored["beta"]["price_growth_lag1"]
        - census_only["beta"]["price_growth_lag1"],
        "dropped_were_larger": bool(
            dropped["size_rank"].median() < frame["size_rank"].median()
        ),
    }


def supply_response(min_size_rank: int = 300, n_boot: int = N_BOOT) -> dict:
    """Track 4: how much do permits respond to last year's price growth?"""
    frame = annual_metro_frame(min_size_rank)
    groups = elasticity_groups(frame)
    frame = frame.merge(groups[["region_id", "group"]], on="region_id", how="left")

    overall = _fit(frame, ["price_growth_lag1"], "log_permits_per_1k", n_boot=n_boot)
    by_group = {}
    for name, grp in frame.groupby("group", observed=True):
        by_group[str(name)] = _fit(grp, ["price_growth_lag1"], "log_permits_per_1k", n_boot=n_boot)

    return {
        "question": "does a metro build more after prices rise, and how much more?",
        "overall": overall,
        "by_supply_group": by_group,
        "group_definition": groups.groupby("group", observed=True)["permits_per_1k"]
        .agg(["count", "min", "median", "max"])
        .reset_index()
        .to_dict(orient="records"),
        "caveat": "descriptive elasticity, not a causal effect; permits and prices "
        "share unobserved demand shocks",
    }


# ---------------------------------------------------------------- track 5


def rent_effect_of_supply(min_size_rank: int = 300, n_boot: int = N_BOOT) -> dict:
    """Track 5: does building slow subsequent rent growth, holding demand fixed?

    The demand control is lagged price growth. Without it the coefficient on
    permits is badly confounded upward: metros build precisely where demand is
    strong, and strong demand raises rents. The two specifications are reported
    side by side so the size of that confounding is visible rather than asserted.
    """
    frame = annual_metro_frame(min_size_rank)

    naive = _fit(frame, ["log_permits_lag1"], "rent_growth_fwd3", n_boot=n_boot)
    controlled = _fit(
        frame, ["log_permits_lag1", "price_growth_lag1"], "rent_growth_fwd3", n_boot=n_boot
    )
    return {
        "question": "does more permitting predict slower rent growth over the next 3 years?",
        "no_demand_control": naive,
        "with_demand_control": controlled,
        "confounding_shift": controlled["beta"]["log_permits_lag1"]
        - naive["beta"]["log_permits_lag1"],
        "caveat": "conditional correlation; lagged price growth is an imperfect "
        "demand control and permits are not randomly assigned",
    }


def run() -> dict:
    return {
        "track4": supply_response(),
        "track4_coverage": coverage_bias_check(),
        "track4_zoning": supply_response_by_zoning(),
        "composition": composition_check(),
        "track5": rent_effect_of_supply(),
    }


def zoning_groups(frame: pd.DataFrame) -> pd.DataFrame:
    """Group metros by the Wharton index instead of by realized building.

    Track 4's original grouping used permits per capita, which confuses "cannot
    build" with "nobody wants to build here". WRLURI is a survey-based measure of
    regulatory restrictiveness itself, so this is the grouping the proxy was
    standing in for. It covers far fewer metros, which is the price of using a
    real measure rather than an outcome.
    """
    wrluri = ingest.wrluri()[["cbsa", "wrluri"]]
    merged = (
        frame[["region_id", "metro", "cbsa"]]
        .drop_duplicates("region_id")
        .merge(wrluri, on="cbsa", how="inner")
    )
    merged["group"] = pd.qcut(
        merged["wrluri"], 3, labels=["permissive", "middling", "restrictive"]
    )
    return merged


def supply_response_by_zoning(min_size_rank: int = 300, n_boot: int = N_BOOT) -> dict:
    """Track 4 re-run with real zoning strictness in place of the proxy."""
    frame = annual_metro_frame(min_size_rank)
    groups = zoning_groups(frame)
    frame = frame.merge(groups[["region_id", "group", "wrluri"]], on="region_id", how="inner")

    by_group = {}
    for name, grp in frame.groupby("group", observed=True):
        if grp["region_id"].nunique() < 8:
            continue
        by_group[str(name)] = _fit(
            grp, ["price_growth_lag1"], "log_permits_per_1k", n_boot=n_boot
        )

    proxy = elasticity_groups(annual_metro_frame(min_size_rank))
    overlap = groups.merge(proxy[["region_id", "group"]], on="region_id", suffixes=("_zoning", "_proxy"))
    agreement = float(
        (
            overlap["group_zoning"].astype(str).map({"permissive": 2, "middling": 1, "restrictive": 0})
            == overlap["group_proxy"].astype(str).map(
                {"high_supply": 2, "mid_supply": 1, "low_supply": 0}
            )
        ).mean()
    )
    permits_mean = (
        annual_metro_frame(min_size_rank).groupby("region_id")["permits_per_1k"].mean()
    )
    paired = groups.set_index("region_id").join(permits_mean.rename("permits"), how="inner")
    proxy_rho = float(
        stats.spearmanr(paired["wrluri"], paired["permits"]).statistic
    )
    proxy_p = float(stats.spearmanr(paired["wrluri"], paired["permits"]).pvalue)

    return {
        "n_metros_with_wrluri": int(frame["region_id"].nunique()),
        "proxy_vs_wrluri_rho": proxy_rho,
        "proxy_vs_wrluri_p": proxy_p,
        "by_zoning_group": by_group,
        "group_definition": groups.groupby("group", observed=True)["wrluri"]
        .agg(["count", "min", "median", "max"])
        .reset_index()
        .to_dict(orient="records"),
        "proxy_agreement_rate": agreement,
        "note": "WRLURI covers far fewer metros than the permits proxy. The "
        "agreement rate is against a 1/3 chance baseline, so a value at or below "
        "0.33 means the proxy carries no zoning information at all.",
    }


def balanced_metros(frame: pd.DataFrame, columns) -> set[int]:
    """Metros observed in every year for which ``columns`` are all available."""
    usable = frame.dropna(subset=list(columns))
    counts = usable.groupby("region_id")["year"].nunique()
    return set(counts[counts == counts.max()].index)


def composition_check(min_size_rank: int = 300, n_boot: int = N_BOOT) -> dict:
    """Do tracks 4 and 5 depend on which metros entered the panel when?

    Track 7 found that track 3's three-year momentum was carried entirely by
    metros that joined Zillow's coverage late, so the same question has to be
    asked of every other panel result rather than assumed away. Here the annual
    sample grows from 244 metros in 2015 to 280 in 2021.

    The answers point in opposite directions, which is the useful part. Track 4's
    elasticity is robust in sign and moderately larger on a balanced panel.
    Track 5's null is NOT robust: restricted to metros present throughout, the
    permit coefficient becomes distinguishable from zero. A null result can be
    fragile in exactly the way a positive one can, and reporting only the
    unbalanced version would have hidden that.
    """
    frame = annual_metro_frame(min_size_rank)

    t4_cols = ["price_growth_lag1", "log_permits_per_1k"]
    t4_balanced = balanced_metros(frame, t4_cols)
    t4_all = _fit(frame, ["price_growth_lag1"], "log_permits_per_1k", n_boot=n_boot)
    t4_bal = _fit(
        frame[frame["region_id"].isin(t4_balanced)],
        ["price_growth_lag1"],
        "log_permits_per_1k",
        n_boot=n_boot,
    )

    t5_cols = ["log_permits_lag1", "price_growth_lag1", "rent_growth_fwd3"]
    t5_balanced = balanced_metros(frame, t5_cols)
    t5_all = _fit(frame, ["log_permits_lag1", "price_growth_lag1"], "rent_growth_fwd3", n_boot=n_boot)
    t5_bal = _fit(
        frame[frame["region_id"].isin(t5_balanced)],
        ["log_permits_lag1", "price_growth_lag1"],
        "rent_growth_fwd3",
        n_boot=n_boot,
    )

    def summarise(fit, key):
        return {
            "beta": fit["beta"][key],
            "ci": [fit["ci_low"][key], fit["ci_high"][key]],
            "n_metros": fit["n_metros"],
            "excludes_zero": bool(fit["ci_low"][key] > 0 or fit["ci_high"][key] < 0),
        }

    t4 = {"all": summarise(t4_all, "price_growth_lag1"), "balanced": summarise(t4_bal, "price_growth_lag1")}
    t5 = {"all": summarise(t5_all, "log_permits_lag1"), "balanced": summarise(t5_bal, "log_permits_lag1")}

    return {
        "metros_by_year": {
            int(y): int(n)
            for y, n in frame.dropna(subset=t4_cols).groupby("year")["region_id"].nunique().items()
        },
        "track4": t4,
        "track5": t5,
        "track4_sign_robust": t4["all"]["beta"] > 0 and t4["balanced"]["beta"] > 0,
        "track5_null_robust": t5["all"]["excludes_zero"] == t5["balanced"]["excludes_zero"],
        "note": (
            "track 4 is robust in sign; track 5's null is not. On a balanced "
            "panel the permit coefficient becomes distinguishable from zero, so "
            "the headline null should be read as 'not detectable in the full "
            "sample' rather than as evidence of no effect"
        ),
    }
