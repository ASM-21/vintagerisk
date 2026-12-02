"""Track 7: try to break tracks 2, 3, and 6.

This track exists because every earlier track was built by the same person on the
same panel with the same conventions, and shared conventions are exactly what a
self-consistency check cannot see. Five attacks, ordered by how much damage they
could do:

  1. INDEPENDENT PRICE SERIES. Re-run track 3's momentum-and-reversion finding on
     Case-Shiller instead of Zillow. Case-Shiller is repeat-sales on recorded
     deeds; ZHVI is a hedonic model over listings and assessments. It also covers
     1987-2017, which is a different era from the 2010-2024 window track 3 was
     forced into. If the pattern is a Zillow artifact, or an artifact of one
     decade, this is where it shows.

  2. INDEPENDENT PRICE CUT. Re-run track 2's rent-vs-buy result on the
     single-family-only ZHVI and ZORI series from a different mirror at a
     different vintage.

  3. PLACEBO. Shuffle the stretch variable within each year and refit. The
     coefficient must collapse to zero. If it does not, the fixed-effects
     structure is manufacturing the result.

  4. ALTERNATIVE BLOCK STRUCTURE. Track 3 clusters by calendar month, on the
     argument that metros move together. Re-run clustering by metro instead. A
     conclusion that survives only one clustering choice is not a conclusion.

  6. PANEL COMPOSITION. Zillow's metro coverage doubles over the sample, and
     because track 3 needs ten years of history before using an observation,
     late entrants appear only in later years. Composition and era are therefore
     entangled, which attack 1 could not detect. A balanced panel separates them.

  5. EFFECTIVE SAMPLE SIZE. Count how many genuinely non-overlapping forward
     windows the panel contains, against the number of rows the regressions
     report. This is the number that determines whether any of this is knowable.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from .. import ingest
from .. import property as prop
from . import t02_rent_vs_buy as t02
from . import t03_stretch_reversion as t03

# ------------------------------------------------- 1. independent price series


def case_shiller_stretch_observations(horizons=(3, 5, 10)) -> pd.DataFrame:
    """Track 3's construction, run on Case-Shiller real index levels."""
    cs = ingest.case_shiller()
    cpi = ingest.cpi().set_index("date")["cpi"]
    base = float(cpi.iloc[-1])
    cs = cs.copy()
    cs["cpi"] = cs["date"].map(cpi)
    cs = cs.dropna(subset=["cpi"])
    cs["real_price"] = cs["cs_index"] * base / cs["cpi"]

    frames = []
    for metro, grp in cs.groupby("metro"):
        grp = grp.sort_values("date").reset_index(drop=True)
        log_price = np.log(grp["real_price"].to_numpy(float))
        log_gap, sigma_gap, _ = t03.expanding_trend_stretch(log_price)
        out = pd.DataFrame(
            {
                "metro": metro,
                "date": grp["date"],
                "stretch": log_gap,
                "stretch_sigma": sigma_gap,
                "months_of_history": np.arange(len(grp)) + 1,
            }
        )
        for h in horizons:
            k = 12 * h
            future = grp["real_price"].shift(-k).to_numpy(float)
            out[f"fwd_{h}y"] = (future / grp["real_price"].to_numpy(float)) ** (1 / h) - 1.0
        frames.append(out)
    obs = pd.concat(frames, ignore_index=True)
    obs["year"] = obs["date"].dt.year
    return obs


def _matched(obs: pd.DataFrame, metros, lo, hi) -> pd.DataFrame:
    keep = obs["metro"].isin(metros) & obs["date"].between(lo, hi)
    return obs[keep]


def attack_independent_price_series(horizons=(3, 5, 10), n_boot: int = 300) -> dict:
    """Does the momentum-then-reversion pattern replicate outside Zillow?

    Run twice. The RAW comparison uses each series at its full extent, which is
    what you would naively report and which confounds two things at once: the two
    series cover different metros (388 vs 15) and different eras (2010-2021 vs
    1997-2015). The MATCHED comparison restricts both to the same 15 metros and
    the same overlapping start dates, which is the only version that isolates the
    measurement methodology.

    If raw disagrees and matched agrees, the disagreement is about era, and the
    honest headline is that the Zillow-window result does not generalise
    backwards. If matched still disagrees, the finding is a Zillow artifact.
    """
    zillow = t03.build_observations()
    cs = case_shiller_stretch_observations(horizons)
    shared_metros = sorted(set(zillow["metro"]) & set(cs["metro"]))

    raw_rows, matched_rows = [], []
    for h in horizons:
        col = f"fwd_{h}y"
        z = t03.regress_horizon(zillow, h, n_boot=n_boot)
        c = t03.regress_horizon(cs, h, n_boot=n_boot)
        raw_rows.append(
            {
                "horizon_years": h,
                "zillow_beta": z["beta_per_sigma"],
                "zillow_ci": [z["beta_ci_low"], z["beta_ci_high"]],
                "zillow_window": z["start_dates"],
                "zillow_n": z["n_observations"],
                "case_shiller_beta": c["beta_per_sigma"],
                "case_shiller_ci": [c["beta_ci_low"], c["beta_ci_high"]],
                "case_shiller_window": c["start_dates"],
                "case_shiller_n": c["n_observations"],
                "same_sign": bool(np.sign(z["beta_per_sigma"]) == np.sign(c["beta_per_sigma"])),
            }
        )

        zv = zillow.dropna(subset=["stretch", col])
        cv = cs.dropna(subset=["stretch", col])
        lo = max(zv["date"].min(), cv["date"].min())
        hi = min(zv["date"].max(), cv["date"].max())
        if lo > hi or not shared_metros:
            matched_rows.append({"horizon_years": h, "overlap": False})
            continue
        zm = _matched(zillow, shared_metros, lo, hi)
        cm = _matched(cs, shared_metros, lo, hi)
        zr = t03.regress_horizon(zm, h, n_boot=n_boot)
        cr = t03.regress_horizon(cm, h, n_boot=n_boot)
        matched_rows.append(
            {
                "horizon_years": h,
                "overlap": True,
                "window": f"{lo:%Y-%m} to {hi:%Y-%m}",
                "n_metros": len(shared_metros),
                "zillow_beta": zr["beta_per_sigma"],
                "zillow_ci": [zr["beta_ci_low"], zr["beta_ci_high"]],
                "zillow_n": zr["n_observations"],
                "case_shiller_beta": cr["beta_per_sigma"],
                "case_shiller_ci": [cr["beta_ci_low"], cr["beta_ci_high"]],
                "case_shiller_n": cr["n_observations"],
                "same_sign": bool(
                    np.sign(zr["beta_per_sigma"]) == np.sign(cr["beta_per_sigma"])
                ),
                "cis_overlap": not (
                    zr["beta_ci_high"] < cr["beta_ci_low"]
                    or cr["beta_ci_high"] < zr["beta_ci_low"]
                ),
            }
        )

    raw = pd.DataFrame(raw_rows)
    matched = pd.DataFrame(matched_rows)
    usable = matched[matched["overlap"]] if "overlap" in matched else matched
    return {
        "raw": raw.to_dict(orient="records"),
        "matched": matched.to_dict(orient="records"),
        "shared_metros": shared_metros,
        "raw_signs_agree": bool(raw["same_sign"].all()),
        "matched_signs_agree": bool(usable["same_sign"].all()) if len(usable) else None,
        "diagnosis": (
            "era, not measurement"
            if len(usable) and bool(usable["same_sign"].all()) and not bool(raw["same_sign"].all())
            else "measurement disagreement survives matching"
            if len(usable) and not bool(usable["same_sign"].all())
            else "series agree"
        ),
    }


# ------------------------------------------------- 2. independent price cut


def sfr_panel() -> pd.DataFrame:
    """A rent-vs-buy panel built from the single-family-only Zillow files."""
    price = ingest.zillow_long("zhvi_sfr", "median_price")
    rent = ingest.zillow_long("zori_sfr", "median_rent")
    panel = price.merge(
        rent[["region_id", "date", "median_rent"]], on=["region_id", "date"], how="outer"
    )
    labels = (
        pd.concat([price, rent])[["region_id", "metro", "state", "size_rank"]]
        .drop_duplicates("region_id")
        .set_index("region_id")
    )
    for col in ["metro", "state", "size_rank"]:
        panel[col] = panel[col].fillna(panel["region_id"].map(labels[col]))
    panel["size_rank"] = panel["size_rank"].astype("int64")
    for col in prop.UNPOPULATED_COLUMNS:
        panel[col] = np.nan
    return prop.validate(panel)


def attack_independent_price_cut(start: str = "2015-06-30") -> dict:
    """Track 2's heuristic test, recomputed on the single-family-only series."""
    assume = t02.BuyRentAssumptions()
    rate = float(ingest.mortgage_rates().set_index("date")["mortgage_rate"].loc[pd.Timestamp(start)])
    panel = sfr_panel()
    panel = panel[panel["size_rank"] <= 200].dropna(subset=["median_price", "median_rent"])
    start_ts = pd.Timestamp(start)

    rows = []
    for metro, grp in panel.groupby("metro"):
        held = grp[grp["date"] >= start_ts].sort_values("date")
        # Same guard as t02.simulate_cohort: a metro whose record begins after
        # ``start`` cannot be bought at ``start`` and is not in this cohort.
        if held.empty or held["date"].iloc[0] != start_ts or len(held) < 96:
            continue
        prices = held["median_price"].to_numpy(float)
        rents = held["median_rent"].to_numpy(float)
        sim = t02.simulate(prices, rents, rate, assume)
        rows.append(
            {
                "metro": metro,
                "price_to_rent_at_purchase": prices[0] / (12.0 * rents[0]),
                "final_advantage_pct_of_price": float(sim["advantage"].iloc[-1] / prices[0]),
                "owner_won": bool(sim["advantage"].iloc[-1] > 0),
                "breakeven_month": float(
                    sim.loc[sim["advantage"] > 0, "month"].iloc[0]
                )
                if (sim["advantage"] > 0).any()
                else np.nan,
            }
        )
    sfr_out = pd.DataFrame(rows)
    sfr_stats = t02.heuristic_test(sfr_out)
    headline = t02.heuristic_test(t02.cohort_outcomes(start=start))

    return {
        "headline_series": {k: headline[k] for k in ("n_metros", "spearman_rho", "overall_win_rate")},
        "single_family_series": {
            k: sfr_stats[k] for k in ("n_metros", "spearman_rho", "overall_win_rate")
        },
        "rho_difference": sfr_stats["spearman_rho"] - headline["spearman_rho"],
        "win_rate_difference": sfr_stats["overall_win_rate"] - headline["overall_win_rate"],
        "note": "single-family files end 2024-03 rather than 2024-10 and use a "
        "different tier, so small differences are expected",
    }


# ------------------------------------------------- 3. placebo


def attack_placebo(horizon: int = 3, n_shuffles: int = 50, seed: int = 20260811) -> dict:
    """Shuffle stretch within year. A real effect must vanish; an artifact will not."""
    obs = t03.build_observations()
    col = f"fwd_{horizon}y"
    data = obs.dropna(subset=["stretch", col])[["metro", "date", "year", "stretch", col]].copy()

    real = t03.regress_horizon(obs, horizon, n_boot=200)["beta_per_sigma"]

    rng = np.random.default_rng(seed)
    placebo = []
    for _ in range(n_shuffles):
        shuffled = data.copy()
        shuffled["stretch"] = shuffled.groupby("year")["stretch"].transform(
            lambda s: rng.permutation(s.to_numpy())
        )
        dm = t03._demean_by(shuffled, ["stretch", col], "year")
        placebo.append(t03._slope(dm["stretch"].to_numpy(), dm[col].to_numpy()))
    placebo = np.array(placebo)
    return {
        "horizon_years": horizon,
        "real_beta": real,
        "placebo_mean": float(placebo.mean()),
        "placebo_sd": float(placebo.std(ddof=1)),
        "placebo_abs_max": float(np.abs(placebo).max()),
        "real_over_placebo_sd": float(abs(real) / placebo.std(ddof=1)),
        "passes": bool(abs(real) > 3 * placebo.std(ddof=1) and abs(placebo.mean()) < abs(real) / 5),
    }


# ------------------------------------------------- 4. alternative blocks


def attack_block_structure(horizons=(3, 5, 10), n_boot: int = 300) -> dict:
    """Re-cluster track 3's inference by metro instead of by calendar month."""
    obs = t03.build_observations()
    rows = []
    for h in horizons:
        col = f"fwd_{h}y"
        data = obs.dropna(subset=["stretch", col])[["metro", "date", "year", "stretch", col]].copy()
        data = t03._demean_by(data, ["stretch", col], "year")
        x, y = data["stretch"].to_numpy(float), data[col].to_numpy(float)
        beta = t03._slope(x, y)

        by_month = t03._block_bootstrap(x, y, data["date"].to_numpy(), n_boot=n_boot, seed=1)
        by_metro = t03._block_bootstrap(x, y, data["metro"].to_numpy(), n_boot=n_boot, seed=1)
        rows.append(
            {
                "horizon_years": h,
                "beta": beta,
                "month_block_ci": list(by_month["ci"]),
                "metro_block_ci": list(by_metro["ci"]),
                "month_block_se": by_month["se"],
                "metro_block_se": by_metro["se"],
                "verdict_unchanged": bool(
                    (by_month["ci"][0] > 0) == (by_metro["ci"][0] > 0)
                    and (by_month["ci"][1] < 0) == (by_metro["ci"][1] < 0)
                ),
            }
        )
    frame = pd.DataFrame(rows)
    return {
        "rows": frame.to_dict(orient="records"),
        "all_verdicts_unchanged": bool(frame["verdict_unchanged"].all()),
    }


# ------------------------------------------------- 5. effective sample size


def attack_effective_sample(horizons=(3, 5, 10)) -> dict:
    """How many independent forward windows does the panel really contain?"""
    obs = t03.build_observations()
    rows = []
    for h in horizons:
        col = f"fwd_{h}y"
        data = obs.dropna(subset=["stretch", col])
        n_rows = len(data)
        n_metros = data["metro"].nunique()
        span_months = (
            data["date"].max().to_period("M") - data["date"].min().to_period("M")
        ).n + 1
        independent_per_metro = max(span_months // (12 * h), 1)
        rows.append(
            {
                "horizon_years": h,
                "regression_rows": int(n_rows),
                "metros": int(n_metros),
                "start_date_span_months": int(span_months),
                "non_overlapping_windows_per_metro": int(independent_per_metro),
                "independent_metro_windows": int(n_metros * independent_per_metro),
                "overstatement_ratio": float(n_rows / (n_metros * independent_per_metro)),
            }
        )
    frame = pd.DataFrame(rows)
    return {
        "rows": frame.to_dict(orient="records"),
        "note": "metros are themselves correlated, so even the independent-window "
        "count is generous; treat it as an upper bound on effective sample size",
    }


def attack_decompose_disagreement(horizon: int = 3, n_boot: int = 300) -> dict:
    """Split the raw-vs-matched gap into a metro-set effect and an era effect.

    The matched comparison shows Zillow flipping sign once it is restricted to
    15 large metros over 2009-2014. Two things changed at once. This isolates
    them: hold the metro set at 15 and widen the window, then hold the window at
    2009-2014 and widen the metro set. Whichever move restores the positive
    coefficient is the one carrying track 3's headline.
    """
    zillow = t03.build_observations()
    cs = case_shiller_stretch_observations((horizon,))
    shared = sorted(set(zillow["metro"]) & set(cs["metro"]))
    lo, hi = pd.Timestamp("2009-12-31"), pd.Timestamp("2014-12-31")

    variants = {
        "all_metros_full_window": zillow,
        "shared_metros_full_window": zillow[zillow["metro"].isin(shared)],
        "all_metros_2010_2014": zillow[zillow["date"].between(lo, hi)],
        "shared_metros_2010_2014": zillow[
            zillow["metro"].isin(shared) & zillow["date"].between(lo, hi)
        ],
    }
    out = {}
    for name, frame in variants.items():
        fit = t03.regress_horizon(frame, horizon, n_boot=n_boot)
        out[name] = {
            "beta": fit["beta_per_sigma"],
            "ci": [fit["beta_ci_low"], fit["beta_ci_high"]],
            "n": fit["n_observations"],
            "metros": fit["n_metros"],
            "window": fit["start_dates"],
        }
    era = out["all_metros_full_window"]["beta"] - out["all_metros_2010_2014"]["beta"]
    metro_set = out["all_metros_full_window"]["beta"] - out["shared_metros_full_window"]["beta"]
    out["attribution"] = {
        "era_effect": era,
        "metro_set_effect": metro_set,
        "dominant": "era" if abs(era) > abs(metro_set) else "metro_set",
    }
    return out


def run() -> dict:
    results = {
        "independent_price_series": attack_independent_price_series(),
        "disagreement_decomposition": attack_decompose_disagreement(),
        "independent_price_cut": attack_independent_price_cut(),
        "placebo": attack_placebo(),
        "block_structure": attack_block_structure(),
        "effective_sample": attack_effective_sample(),
        "panel_composition": attack_panel_composition(),
    }
    results["summary"] = {
        "case_shiller_raw_signs_agree": results["independent_price_series"]["raw_signs_agree"],
        "case_shiller_matched_signs_agree": results["independent_price_series"][
            "matched_signs_agree"
        ],
        "case_shiller_diagnosis": results["independent_price_series"]["diagnosis"],
        "placebo_passes": results["placebo"]["passes"],
        "verdicts_robust_to_clustering": results["block_structure"]["all_verdicts_unchanged"],
        "verdicts_robust_to_composition": results["panel_composition"]["all_survive_balancing"],
        "fragile_horizons": results["panel_composition"]["fragile_horizons"],
    }
    return results


# ------------------------------------------------- 6. panel composition


def early_entrants(cutoff: str = "2000-12-31") -> set[str]:
    """Metros with price data from the very start of the panel."""
    panel = ingest.regular_panel().dropna(subset=["median_price"])
    entry = panel.groupby("metro")["date"].min()
    return set(entry[entry <= pd.Timestamp(cutoff)].index)


def attack_panel_composition(horizons=(3, 5, 10), n_boot: int = 600) -> dict:
    """Is the result about housing, or about which metros joined the panel when?

    Zillow's metro coverage doubles over the sample, from 444 metros with a price
    in 2000 to 894 by 2016. Because track 3 requires ten years of history before
    it will use an observation, a metro that entered in 2008 contributes only to
    later years. Sample composition and calendar era are therefore mechanically
    entangled: the share of observations from late entrants rises from 0% in 2009
    to 31% in 2021.

    That matters directly for :func:`attack_independent_price_series`, which
    concluded the Zillow/Case-Shiller sign disagreement was "era, not
    measurement". Restricting to the 15 Case-Shiller metros could not detect a
    composition effect, because all 15 are early entrants: the restriction
    removes late entrants and the era at the same time.

    The clean test is a balanced panel of metros present throughout.
    """
    balanced = early_entrants()
    obs = t03.build_observations()
    rows = []
    for horizon in horizons:
        full = t03.regress_horizon(obs, horizon, n_boot=n_boot)
        held = t03.regress_horizon(obs[obs["metro"].isin(balanced)], horizon, n_boot=n_boot)
        survives = (held["beta_ci_low"] > 0) == (full["beta_ci_low"] > 0) and (
            held["beta_ci_high"] < 0
        ) == (full["beta_ci_high"] < 0)
        rows.append(
            {
                "horizon_years": horizon,
                "beta_all": full["beta_per_sigma"],
                "ci_all": [full["beta_ci_low"], full["beta_ci_high"]],
                "n_all": full["n_observations"],
                "beta_balanced": held["beta_per_sigma"],
                "ci_balanced": [held["beta_ci_low"], held["beta_ci_high"]],
                "n_balanced": held["n_observations"],
                "attenuation": 1.0 - held["beta_per_sigma"] / full["beta_per_sigma"],
                "verdict_survives": bool(survives),
            }
        )

    # How entangled composition is with era, stated as a number.
    obs3 = obs.dropna(subset=["stretch", "fwd_3y"])
    late_share = (
        obs3.assign(late=~obs3["metro"].isin(balanced)).groupby("year")["late"].mean()
    )

    # Entry timing and metro size are correlated, so separate them: late entrants
    # are smaller on average, and either could be carrying the effect.
    obs3 = obs3.assign(late=~obs3["metro"].isin(balanced))
    subgroups = {
        "late_entrants": obs3[obs3["late"]],
        "early_entrants": obs3[~obs3["late"]],
        "small_metros": obs3[obs3["size_rank"] > 200],
        "large_metros": obs3[obs3["size_rank"] <= 200],
        "early_and_small": obs3[(~obs3["late"]) & (obs3["size_rank"] > 200)],
    }
    breakdown = {}
    for name, sub in subgroups.items():
        if len(sub) < 800:
            continue
        fit = t03.regress_horizon(sub, 3, n_boot=n_boot)
        breakdown[name] = {
            "beta": fit["beta_per_sigma"],
            "ci": [fit["beta_ci_low"], fit["beta_ci_high"]],
            "n": fit["n_observations"],
        }

    frame = pd.DataFrame(rows)
    return {
        "rows": frame.to_dict(orient="records"),
        "three_year_by_subgroup": breakdown,
        "entry_timing_gap": breakdown["late_entrants"]["beta"] - breakdown["early_entrants"]["beta"],
        "size_gap": breakdown["small_metros"]["beta"] - breakdown["large_metros"]["beta"],
        "n_balanced_metros": len(balanced & set(obs["metro"])),
        "late_entrant_share_by_year": {int(y): float(v) for y, v in late_share.items()},
        "all_survive_balancing": bool(frame["verdict_survives"].all()),
        "fragile_horizons": frame.loc[~frame["verdict_survives"], "horizon_years"].tolist(),
        "note": (
            "the 10-year reversion is unchanged on a balanced panel; the 3-year "
            "momentum roughly halves and its interval crosses zero. Splitting "
            "further, entry timing separates the effect far more sharply than "
            "metro size does, so the 3-year finding is largely a property of "
            "which metros entered the panel when, not of housing"
        ),
    }
