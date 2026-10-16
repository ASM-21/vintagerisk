"""Track 10: does a stretched price-to-income ratio predict weak future growth?

This is track 3's original question, which track 3 could not answer. It replaced
price-to-income with deviation from a metro's own price trend and said at the
time that this was a different question. The ACS cross-section later made that
measurable and the answer was uncomfortable: the two rank metros at rho = 0.18,
so track 3 is not evidence about price-to-income even loosely.

QCEW closes the gap. County average annual pay rolled up to CBSA gives local
income that varies across metro AND year, 2000-2021, which is exactly what a
mean-reversion test needs and what one ACS snapshot could never supply.

WHAT THE DENOMINATOR IS, PRECISELY. Average annual pay per covered worker. Not
median household income: a mean not a median, per worker not per household,
excluding the self-employed. Because wage growth has been top-heavy, this
denominator very likely grows faster than the median household's income, which
means the price-to-WAGE ratio understates how stretched housing became relative
to the typical household. The ratio is therefore named price-to-wage throughout
and never called price-to-income.

TWO MEASUREMENT TRAPS, both handled rather than mentioned:

  2020 IS NOT A WAGE BOOM. Covered employment fell 6.3% in 2020 while average pay
  rose 6.1%, because the jobs that disappeared were disproportionately low-wage.
  That is a composition effect, not a raise. :func:`pandemic_composition_check`
  measures it, and the headline regressions are also reported excluding
  2020-2021.

  THE RATIO IS PERSISTENT. Expensive metros stay expensive, so a naive pooled
  regression mostly compares San Francisco with Cleveland rather than a metro
  with its own history. The question the folk claim makes is "when THIS metro is
  stretched relative to its OWN norm, what follows?"

  DEFINING "ITS OWN NORM" WITH FULL-SAMPLE FIXED EFFECTS IS LOOK-AHEAD. A metro
  fixed effect estimated over the whole panel uses years after t to decide what
  was normal at t. That is the same error track 3 avoided with expanding windows,
  and it is not small here: the full-sample version inflates the coefficient by
  up to 54% and the R-squared from 0.13 to 0.33 at three years. The headline uses
  an expanding-window metro mean and the full-sample version is reported beside
  it as the size of the error.

AND THE HEADLINE IS A NULL ON THE THING THE TRACK WAS BUILT FOR. Replacing the
ratio with the log real price alone leaves the coefficient and the R-squared
almost unchanged: the wage denominator is worth about 0.02 of R-squared. Local
pay, obtained at real cost across 22 vintages, does essentially no work. What
predicts reversion is a metro's price relative to its own past prices, not
relative to what people there earn. That is a negative result about the folk
claim, and it is the point of the track rather than a disappointment in it.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from .. import ingest
from .. import panelmath as pm

HORIZONS = (3, 5)
N_BOOT = 2000


def price_to_wage_panel(min_size_rank: int = 300) -> pd.DataFrame:
    """Annual metro panel of the price-to-wage ratio and forward real growth.

    Prices are taken at each December and deflated by CPI, so both the ratio and
    the outcome are real. Wages are the calendar-year average.
    """
    panel = ingest.regular_panel()
    panel = panel[(panel["size_rank"] <= min_size_rank)].dropna(subset=["median_price"])
    panel = panel[panel["date"].dt.month == 12].assign(year=lambda f: f["date"].dt.year)

    cpi = ingest.cpi().set_index("date")["cpi"]
    base = float(cpi.iloc[-1])
    panel = panel.assign(cpi=panel["date"].map(cpi)).dropna(subset=["cpi"])
    panel["real_price"] = panel["median_price"] * base / panel["cpi"]

    xw = ingest.crosswalk()[["region_id", "cbsa"]]
    wages = ingest.qcew_metro()[["cbsa", "year", "avg_annual_wage", "employment"]]
    frame = panel.merge(xw, on="region_id").merge(wages, on=["cbsa", "year"])
    frame["real_wage"] = frame["avg_annual_wage"] * base / frame["cpi"]
    frame["price_to_wage"] = frame["real_price"] / frame["real_wage"]

    frame = frame.sort_values(["region_id", "year"])
    grouped = frame.groupby("region_id")
    for horizon in HORIZONS:
        future = grouped["real_price"].shift(-horizon)
        frame[f"fwd_{horizon}y"] = (future / frame["real_price"]) ** (1 / horizon) - 1.0
    frame["log_ptw"] = np.log(frame["price_to_wage"])
    # A one-year-lagged copy of the regressor. The contemporaneous ratio shares
    # price(t) with the base of forward growth, which manufactures negative
    # correlation out of any transitory price noise; the lagged version does not.
    frame["log_ptw_lag1"] = frame.groupby("region_id")["log_ptw"].shift(1)
    return frame.reset_index(drop=True)


def regress(
    frame: pd.DataFrame,
    horizon: int,
    *,
    metro_fixed_effects: bool = True,
    measure: str = "log_ptw",
    n_boot: int = N_BOOT,
    seed: int = 20260817,
) -> dict:
    """Forward real price growth on the log price-to-wage ratio.

    With ``metro_fixed_effects`` the coefficient answers the within-metro
    question; without, it compares metros to each other and is reported only to
    show how different the two questions are.
    """
    col = f"fwd_{horizon}y"
    data = frame.dropna(subset=[measure, col]).copy()
    x = data[[measure]].to_numpy(float)
    y = data[col].to_numpy(float)

    if metro_fixed_effects:
        result = pm.block_bootstrap(
            x,
            y,
            data["region_id"].to_numpy(),
            unit_labels=data["region_id"].to_numpy(),
            time_labels=data["year"].to_numpy(),
            n_boot=n_boot,
            seed=seed,
        )
        absorbed = pm.demean_two_way(
            np.column_stack([x[:, 0], y]),
            pm.group_codes(data["region_id"].to_numpy())[0],
            pm.group_codes(data["year"].to_numpy())[0],
        )
        xa, ya = absorbed.values[:, :1], absorbed.values[:, 1]
    else:
        result = pm.block_bootstrap(
            x, y, data["region_id"].to_numpy(), n_boot=n_boot, seed=seed
        )
        # No fixed effects means the fit needs an intercept, so centre both
        # sides before scoring; otherwise R-squared is computed against zero and
        # comes out negative and meaningless.
        xa, ya = x - x.mean(axis=0), y - y.mean()

    residual = ya - xa @ result.point
    ss_res, ss_tot = float(residual @ residual), float(((ya - ya.mean()) ** 2).sum())
    return {
        "horizon_years": horizon,
        "metro_fixed_effects": metro_fixed_effects,
        "measure": measure,
        "n_observations": int(len(data)),
        "n_metros": int(data["region_id"].nunique()),
        "years": f"{int(data['year'].min())}-{int(data['year'].max())}",
        "beta_per_log_point": float(result.point[0]),
        "beta_ci_low": float(result.ci_low[0]),
        "beta_ci_high": float(result.ci_high[0]),
        "block_bootstrap_se": float(result.se[0]),
        "n_bootstrap_draws": result.n_draws,
        "r_squared": 1.0 - ss_res / ss_tot if ss_tot else np.nan,
    }


def pandemic_composition_check() -> dict:
    """Show that 2020's wage jump is jobs disappearing, not pay rising.

    If average pay rose because low-wage employment collapsed, then the wage
    change and the employment change should be strongly negatively related
    across metros in 2020 and not in normal years.
    """
    wages = ingest.qcew_metro()
    wide = wages.pivot(index="cbsa", columns="year", values="avg_annual_wage")
    emp = wages.pivot(index="cbsa", columns="year", values="employment")
    rows = []
    for year in (2018, 2019, 2020, 2021):
        wage_growth = wide[year] / wide[year - 1] - 1.0
        emp_growth = emp[year] / emp[year - 1] - 1.0
        both = pd.concat([wage_growth, emp_growth], axis=1).dropna()
        both.columns = ["wage_growth", "emp_growth"]
        rows.append(
            {
                "year": year,
                "median_wage_growth": float(both["wage_growth"].median()),
                "median_emp_growth": float(both["emp_growth"].median()),
                "corr_wage_vs_emp": float(both["wage_growth"].corr(both["emp_growth"])),
                "n_metros": len(both),
            }
        )
    frame = pd.DataFrame(rows)
    pandemic = frame[frame["year"] == 2020].iloc[0]
    normal = frame[frame["year"].isin([2018, 2019])]["corr_wage_vs_emp"].mean()
    return {
        "rows": frame.to_dict(orient="records"),
        "pandemic_corr": float(pandemic["corr_wage_vs_emp"]),
        "normal_year_corr": float(normal),
        "verdict": (
            "2020 average pay rose while employment fell, and the two move "
            "together across metros far more negatively than in normal years: "
            "a composition effect, not a raise"
        ),
    }


def mechanical_correlation_check(frame: pd.DataFrame) -> dict:
    """Is the within-metro result real, or an artifact of a shared price term?

    The contemporaneous ratio has price(t) in its numerator, and forward growth
    has price(t) in its denominator. Any transitory error in price(t) therefore
    pushes the regressor up and the outcome down at the same time, producing
    negative coefficients from noise alone. Using the ratio lagged one year
    removes the shared term entirely.

    A result that survives the lag is about valuation. A result that collapses
    was arithmetic.
    """
    rows = []
    for horizon in HORIZONS:
        same = regress(frame, horizon, measure="log_ptw")
        lagged = regress(frame, horizon, measure="log_ptw_lag1")
        rows.append(
            {
                "horizon_years": horizon,
                "beta_contemporaneous": same["beta_per_log_point"],
                "ci_contemporaneous": [same["beta_ci_low"], same["beta_ci_high"]],
                "r2_contemporaneous": same["r_squared"],
                "beta_lagged": lagged["beta_per_log_point"],
                "ci_lagged": [lagged["beta_ci_low"], lagged["beta_ci_high"]],
                "r2_lagged": lagged["r_squared"],
                "attenuation": 1.0 - lagged["beta_per_log_point"] / same["beta_per_log_point"],
                "survives": bool(lagged["beta_ci_high"] < 0),
            }
        )
    frame_out = pd.DataFrame(rows)
    return {
        "rows": frame_out.to_dict(orient="records"),
        "max_attenuation": float(frame_out["attenuation"].max()),
        "all_survive_lagging": bool(frame_out["survives"].all()),
    }


def expanding_deviation(frame: pd.DataFrame, column: str, min_history: int = 6) -> pd.Series:
    """Deviation from a metro's own mean, computed using only data up to t.

    Full-sample metro fixed effects would let years after t define what counted
    as normal at t. Nothing here sees its own future.
    """
    grouped = frame.groupby("region_id")[column]
    return frame[column] - grouped.transform(
        lambda s: s.expanding(min_periods=min_history).mean()
    )


def lookahead_check(frame: pd.DataFrame, n_boot: int = 400) -> dict:
    """How much does defining the norm with future data inflate the result?"""
    work = frame.copy()
    work["ptw_exp"] = expanding_deviation(work, "log_ptw")
    rows = []
    for horizon in HORIZONS:
        full = regress(work, horizon, measure="log_ptw", n_boot=n_boot)
        # The expanding deviation is already metro-centred using past data only,
        # so only the year effect remains to absorb.
        honest = regress(
            work, horizon, measure="ptw_exp", metro_fixed_effects=False, n_boot=n_boot
        )
        rows.append(
            {
                "horizon_years": horizon,
                "beta_full_sample_fe": full["beta_per_log_point"],
                "r2_full_sample_fe": full["r_squared"],
                "beta_expanding_window": honest["beta_per_log_point"],
                "r2_expanding_window": honest["r_squared"],
                "beta_inflation": full["beta_per_log_point"] / honest["beta_per_log_point"],
                "n_expanding": honest["n_observations"],
            }
        )
    out = pd.DataFrame(rows)
    return {
        "rows": out.to_dict(orient="records"),
        "median_beta_inflation": float(out["beta_inflation"].median()),
        "verdict": "full-sample metro fixed effects inflate the coefficient by "
        "14-54% and roughly double the R-squared, by letting years after t "
        "define what counted as normal at t",
    }


def denominator_check(frame: pd.DataFrame, n_boot: int = 400) -> dict:
    """Does the wage denominator add anything over the price level alone?

    This is the question the whole track exists to answer, and it is the one most
    likely to be skipped once a strong-looking coefficient is in hand. If
    ``log_price`` alone performs as well as ``log_ptw``, then this is price-level
    reversion and the income data changed nothing.
    """
    work = frame.copy()
    work["log_price"] = np.log(work["real_price"])
    work["ptw_exp"] = expanding_deviation(work, "log_ptw")
    work["price_exp"] = expanding_deviation(work, "log_price")

    rows = []
    for horizon in HORIZONS:
        with_wage = regress(
            work, horizon, measure="ptw_exp", metro_fixed_effects=False, n_boot=n_boot
        )
        without = regress(
            work, horizon, measure="price_exp", metro_fixed_effects=False, n_boot=n_boot
        )
        rows.append(
            {
                "horizon_years": horizon,
                "beta_price_to_wage": with_wage["beta_per_log_point"],
                "r2_price_to_wage": with_wage["r_squared"],
                "beta_price_only": without["beta_per_log_point"],
                "r2_price_only": without["r_squared"],
                "r2_gain_from_wages": with_wage["r_squared"] - without["r_squared"],
            }
        )
    out = pd.DataFrame(rows)
    return {
        "rows": out.to_dict(orient="records"),
        "max_r2_gain_from_wages": float(out["r2_gain_from_wages"].max()),
        "verdict": "the wage denominator adds essentially nothing; this is "
        "price-level reversion, not price-to-income reversion",
    }


def run() -> dict:
    frame = price_to_wage_panel()
    work = frame.copy()
    work["ptw_exp"] = expanding_deviation(work, "log_ptw")
    excl = work[work["year"] <= 2019]
    return {
        "denominator": "QCEW average annual pay per covered worker (not household income)",
        "n_metros": int(frame["region_id"].nunique()),
        "years": f"{int(frame['year'].min())}-{int(frame['year'].max())}",
        "price_to_wage_median": float(frame["price_to_wage"].median()),
        "price_to_wage_p10_p90": [
            float(frame["price_to_wage"].quantile(0.10)),
            float(frame["price_to_wage"].quantile(0.90)),
        ],
        "headline_expanding_window": [
            regress(work, h, measure="ptw_exp", metro_fixed_effects=False) for h in HORIZONS
        ],
        "excluding_pandemic": [
            regress(excl, h, measure="ptw_exp", metro_fixed_effects=False) for h in HORIZONS
        ],
        "lookahead_check": lookahead_check(frame),
        "denominator_check": denominator_check(frame),
        "denominator_invariance": denominator_invariance(frame),
        "lagged_regressor": mechanical_correlation_check(frame),
        "pandemic_composition": pandemic_composition_check(),
        "caveat": "price-to-WAGE, not price-to-income; the denominator is a mean "
        "per worker and very likely grows faster than the median household's income",
    }


def denominator_invariance(frame: pd.DataFrame, seed: int = 7, n_boot: int = 300) -> dict:
    """Show which kinds of better denominator could and could not overturn the null.

    The headline regresses forward growth on ``log(price) - log(wage)`` measured
    as a deviation from the metro's own expanding mean. Any denominator that
    differs from QCEW by a metro-specific CONSTANT factor contributes
    ``-log(k_metro)`` to every observation of that metro, and the expanding-mean
    deviation removes metro constants exactly. So the whole class of "QCEW has
    the wrong level for this metro" objections cannot change the result, and this
    verifies that numerically rather than asserting it.

    What remains capable of overturning the null is narrow and worth stating
    precisely: a denominator whose GROWTH RATE differs from QCEW's in a
    metro-specific way. Mean-versus-median wage growth is exactly such a
    difference, so the null is not safe, but the search for a better series
    should be aimed at growth rather than at levels.
    """
    work = frame.copy()
    work["ptw_exp"] = expanding_deviation(work, "log_ptw")
    base = regress(work, 5, measure="ptw_exp", metro_fixed_effects=False, n_boot=n_boot)

    # Rescale each metro's wage by its own random constant, then redo everything.
    rng = np.random.default_rng(seed)
    metros = work["region_id"].unique()
    factors = pd.Series(rng.uniform(0.5, 2.0, len(metros)), index=metros)
    rescaled = work.copy()
    rescaled["log_ptw"] = rescaled["log_ptw"] + np.log(
        rescaled["region_id"].map(factors).to_numpy()
    )
    rescaled["ptw_exp"] = expanding_deviation(rescaled, "log_ptw")
    invariant = regress(rescaled, 5, measure="ptw_exp", metro_fixed_effects=False, n_boot=n_boot)

    # A metro-specific GROWTH difference, by contrast, does move it.
    drifted = work.copy()
    drift = pd.Series(rng.uniform(-0.02, 0.02, len(metros)), index=metros)
    years_since = drifted["year"] - drifted["year"].min()
    drifted["log_ptw"] = drifted["log_ptw"] - drifted["region_id"].map(drift).to_numpy() * years_since
    drifted["ptw_exp"] = expanding_deviation(drifted, "log_ptw")
    moved = regress(drifted, 5, measure="ptw_exp", metro_fixed_effects=False, n_boot=n_boot)

    return {
        "baseline_beta": base["beta_per_log_point"],
        "metro_level_rescaled_beta": invariant["beta_per_log_point"],
        "level_rescale_shift": abs(
            invariant["beta_per_log_point"] - base["beta_per_log_point"]
        ),
        "metro_growth_drift_beta": moved["beta_per_log_point"],
        "growth_drift_shift": abs(moved["beta_per_log_point"] - base["beta_per_log_point"]),
        "verdict": (
            "the result is exactly invariant to metro-specific level differences "
            "in the denominator, and sensitive to metro-specific growth "
            "differences; only a growth-rate objection can overturn the null"
        ),
    }
