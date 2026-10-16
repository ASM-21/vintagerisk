"""Track 3: when a metro looks stretched, does it actually mean-revert?

ORIGINAL QUESTION was framed on price-to-income. Metro-level income is not
reachable: no mirror of BEA or ACS metro income series turned up, and the one
candidate repo that advertised Census income turned out to fill the column with
a hard-coded placeholder its own code labels "demo fallback". Building
price-to-income from that would be fabrication.

WHAT IS ANSWERED INSTEAD uses two stretch measures the panel can actually
support:

  TREND STRETCH. How far a metro's real price sits above or below its own
  log-linear trend, where the trend is fitted **only on data available at that
  moment**. This is the whole game: fitting the trend on the full sample and
  then testing whether deviations from it predict returns guarantees mean
  reversion by construction, because the trend line is defined to pass through
  the middle of the data you are predicting. Every number here uses an expanding
  window that ends at the observation date.

  PRICE-TO-RENT STRETCH. Percentile of the metro's own price-to-rent multiple.
  Closer in spirit to price-to-income, but ZORI's 2015 start leaves too short a
  history to fit a within-metro distribution and then test a 5- or 10-year
  forward horizon, so it is reported at 3 years only and treated as suggestive.

PSEUDO-REPLICATION is the trap here. 900 metros x 25 years of monthly
observations looks like 200,000 independent data points and is nothing of the
kind: metros move together, and overlapping forward windows share most of their
outcome. Naive pooled standard errors would be roughly an order of magnitude too
small. Inference comes from a block bootstrap over calendar months, which keeps
the entire cross-section of a month together; the naive number is reported
alongside it purely to show the size of the error you would have made.
"""

from __future__ import annotations

import functools

import numpy as np
import pandas as pd

from .. import ingest
from .. import panelmath as pm

MIN_HISTORY_MONTHS = 120

#: Bootstrap draws, raised from 400 once the estimator core moved to
#: :mod:`vintagerisk.panelmath` and a draw became roughly 100x cheaper.
N_BOOT = 2000
HORIZONS = (3, 5, 10)


def real_price_panel() -> pd.DataFrame:
    """Regular panel with prices deflated to constant dollars by CPI-U."""
    panel = ingest.regular_panel()
    cpi = ingest.cpi().set_index("date")["cpi"]
    base = float(cpi.loc[cpi.index[cpi.index <= panel["date"].max()][-1]])
    panel = panel.copy()
    panel["cpi"] = panel["date"].map(cpi)
    panel = panel.dropna(subset=["cpi", "median_price"])
    panel["real_price"] = panel["median_price"] * base / panel["cpi"]
    panel["real_rent"] = panel["median_rent"] * base / panel["cpi"]
    return panel


def expanding_trend_stretch(log_price: np.ndarray, min_history: int = MIN_HISTORY_MONTHS):
    """Deviation from an expanding-window log-linear trend.

    Returns ``(log_gap, sigma_gap, slope)``. ``log_gap`` is the raw deviation in
    log points, so 0.20 means "20% above its own trend"; ``sigma_gap`` divides
    that by the residual sigma of the fit.

    Vectorised via cumulative sums so a full 300-month metro costs one pass
    instead of 300 regressions. At each index ``i`` the slope and intercept use
    observations ``0..i`` only, so nothing about the future leaks into the value
    at ``i``.

    ``sigma_gap`` is deliberately NOT the headline measure. Residual sigma from a
    short expanding window is small (a five-year price path is nearly log-linear),
    which inflates early-sample sigma_gap values and stuffs the extreme deciles
    with 2005-2008 observations. That is not a property of stretched markets, it
    is a property of young regressions. :func:`sigma_scaling_artifact` measures
    the effect; the headline regressions use ``log_gap``.
    """
    n = len(log_price)
    t = np.arange(n, dtype=float)
    count = t + 1.0

    sum_t = np.cumsum(t)
    sum_y = np.cumsum(log_price)
    sum_tt = np.cumsum(t * t)
    sum_ty = np.cumsum(t * log_price)
    sum_yy = np.cumsum(log_price * log_price)

    denom = count * sum_tt - sum_t**2
    with np.errstate(invalid="ignore", divide="ignore"):
        slope = (count * sum_ty - sum_t * sum_y) / denom
        intercept = (sum_y - slope * sum_t) / count
        fitted = intercept + slope * t
        log_gap = log_price - fitted
        rss = sum_yy - intercept * sum_y - slope * sum_ty
        sigma = np.sqrt(np.maximum(rss, 0.0) / np.maximum(count - 2.0, 1.0))
        sigma_gap = log_gap / sigma

    for arr in (log_gap, sigma_gap):
        arr[: min_history - 1] = np.nan
        arr[~np.isfinite(arr)] = np.nan
    return log_gap, sigma_gap, slope


@functools.lru_cache(maxsize=4)
def build_observations(
    horizons=HORIZONS, min_size_rank: int = 400, min_history: int = MIN_HISTORY_MONTHS
) -> pd.DataFrame:
    """One row per metro-month with its stretch and its forward real growth.

    ``min_history`` is an explicit parameter rather than a module global read at
    call time, because :func:`expanding_trend_stretch` binds it as a default
    argument at definition. Rebinding the global therefore has no effect, which
    silently made a specification curve report zero sensitivity to a setting it
    was never actually varying.
    """
    panel = real_price_panel()
    panel = panel[panel["size_rank"] <= min_size_rank]

    frames = []
    for metro, grp in panel.groupby("metro"):
        grp = grp.sort_values("date").reset_index(drop=True)
        if len(grp) < min_history + 12 * min(horizons):
            continue
        log_price = np.log(grp["real_price"].to_numpy(float))
        log_gap, sigma_gap, _ = expanding_trend_stretch(log_price, min_history=min_history)
        out = pd.DataFrame(
            {
                "metro": metro,
                "date": grp["date"],
                "size_rank": grp["size_rank"],
                "real_price": grp["real_price"],
                "months_of_history": np.arange(len(grp)) + 1,
                "stretch": log_gap,
                "stretch_sigma": sigma_gap,
            }
        )
        for h in horizons:
            k = 12 * h
            future = grp["real_price"].shift(-k).to_numpy(float)
            out[f"fwd_{h}y"] = (future / grp["real_price"].to_numpy(float)) ** (1.0 / h) - 1.0
        frames.append(out)

    obs = pd.concat(frames, ignore_index=True)
    obs["year"] = obs["date"].dt.year
    # Cached and shared across tracks 3, 7 and the synthesis, so hand back a
    # copy-on-write-safe frame: callers filter it, they must not mutate it.
    obs.flags.allows_duplicate_labels = False
    return obs


def _demean_by(frame: pd.DataFrame, cols, by: str) -> pd.DataFrame:
    out = frame.copy()
    for col in cols:
        out[col] = out[col] - out.groupby(by)[col].transform("mean")
    return out


def _slope(x: np.ndarray, y: np.ndarray) -> float:
    """Univariate slope. Thin alias so this module reads as one method."""
    return pm.simple_slope(x, y)


def _block_bootstrap(
    x: np.ndarray,
    y: np.ndarray,
    blocks: np.ndarray,
    *,
    n_boot: int = 400,
    seed: int = 0,
    reabsorb_year: np.ndarray | None = None,
) -> dict:
    """Resample whole blocks with replacement.

    Metros move together, so a calendar month is the natural independent block.
    Resampling individual rows would treat 200 metros in one month as 200
    independent draws and shrink the interval by roughly the square root of that.

    ``reabsorb_year`` re-demeans by year inside each draw instead of relying on
    the once-off demeaning of the full sample. See
    :func:`year_absorption_sensitivity` for why both are reported.
    """
    if reabsorb_year is None:
        result = pm.block_bootstrap(x[:, None], y, blocks, n_boot=n_boot, seed=seed)
    else:
        result = pm.block_bootstrap(
            x[:, None],
            y,
            blocks,
            unit_labels=np.zeros(len(y), dtype=np.intp),
            time_labels=reabsorb_year,
            n_boot=n_boot,
            seed=seed,
        )
    return {
        "se": float(result.se[0]),
        "ci": (float(result.ci_low[0]), float(result.ci_high[0])),
        "n_months": result.n_blocks,
        "n_draws": result.n_draws,
    }


def regress_horizon(
    obs: pd.DataFrame,
    horizon: int,
    *,
    measure: str = "stretch",
    year_fixed_effects: bool = True,
    reabsorb_in_draws: bool = True,
    n_boot: int = N_BOOT,
    seed: int = 20260811,
) -> dict:
    """Forward real growth on stretch, with month-block bootstrap inference.

    ``year_fixed_effects`` removes the common national cycle, so the coefficient
    answers "within a given year, did the more stretched metros do worse?" rather
    than "were stretched years followed by bad years?", which is a different and
    much more autocorrelated question.
    """
    col = f"fwd_{horizon}y"
    raw = obs.dropna(subset=[measure, col])[["metro", "date", "year", measure, col]].copy()
    data = _demean_by(raw, [measure, col], "year") if year_fixed_effects else raw

    x = data[measure].to_numpy(float)
    y = data[col].to_numpy(float)
    beta = _slope(x, y)

    # Naive inference, reported only to quantify how wrong it is.
    resid = y - y.mean() - beta * (x - x.mean())
    xc = x - x.mean()
    naive_se = float(np.sqrt((resid @ resid) / max(len(x) - 2, 1) / (xc @ xc)))

    # Re-absorbing the year effects inside every draw is the defensible choice:
    # absorbing once treats the estimated year means as known. It widens the
    # interval by about 2% here and changes no verdict, which
    # `year_absorption_sensitivity` records rather than leaving to trust.
    if year_fixed_effects and reabsorb_in_draws:
        boot = _block_bootstrap(
            raw[measure].to_numpy(float),
            raw[col].to_numpy(float),
            raw["date"].to_numpy(),
            n_boot=n_boot,
            seed=seed,
            reabsorb_year=raw["year"].to_numpy(),
        )
    else:
        boot = _block_bootstrap(x, y, data["date"].to_numpy(), n_boot=n_boot, seed=seed)

    return {
        "horizon_years": horizon,
        "n_observations": int(len(data)),
        "n_metros": int(data["metro"].nunique()),
        "n_months": boot["n_months"],
        "start_dates": f"{data['date'].min():%Y-%m} to {data['date'].max():%Y-%m}",
        "beta_per_sigma": beta,
        "beta_ci_low": boot["ci"][0],
        "beta_ci_high": boot["ci"][1],
        "block_bootstrap_se": boot["se"],
        "naive_se": naive_se,
        "se_understatement_factor": float(boot["se"] / naive_se) if naive_se > 0 else np.nan,
        "r_squared": float(np.corrcoef(x, y)[0, 1] ** 2),
        "measure": measure,
        "year_fixed_effects": year_fixed_effects,
        "reabsorbed_in_draws": bool(year_fixed_effects and reabsorb_in_draws),
        "n_bootstrap_draws": boot["n_draws"],
    }


def year_absorption_sensitivity(obs: pd.DataFrame, horizons=HORIZONS) -> dict:
    """Does it matter whether year effects are absorbed once or inside each draw?

    Absorbing once and then resampling treats the estimated year means as known
    quantities, which understates uncertainty in principle. This measures how
    much, so the choice is documented rather than assumed harmless.
    """
    rows = []
    for horizon in horizons:
        once = regress_horizon(obs, horizon, reabsorb_in_draws=False)
        inside = regress_horizon(obs, horizon, reabsorb_in_draws=True)
        rows.append(
            {
                "horizon_years": horizon,
                "se_once_off": once["block_bootstrap_se"],
                "se_reabsorbed": inside["block_bootstrap_se"],
                "se_ratio": inside["block_bootstrap_se"] / once["block_bootstrap_se"],
                "verdict_unchanged": bool(
                    (once["beta_ci_low"] > 0) == (inside["beta_ci_low"] > 0)
                    and (once["beta_ci_high"] < 0) == (inside["beta_ci_high"] < 0)
                ),
            }
        )
    frame = pd.DataFrame(rows)
    return {
        "rows": frame.to_dict(orient="records"),
        "max_se_inflation": float(frame["se_ratio"].max()),
        "all_verdicts_unchanged": bool(frame["verdict_unchanged"].all()),
    }


def stretch_decile_table(
    obs: pd.DataFrame, horizon: int = 5, measure: str = "stretch"
) -> pd.DataFrame:
    """Mean forward growth by stretch decile, the plain-language version."""
    col = f"fwd_{horizon}y"
    data = obs.dropna(subset=[measure, col]).copy()
    data["decile"] = pd.qcut(data[measure], 10, labels=False, duplicates="drop") + 1
    data["stretch"] = data[measure]
    # The raw column mixes the stretch effect with calendar timing: stretched
    # metros cluster in years that were good for everyone. The excess column
    # removes the year mean and is what the headline regression actually fits.
    data["fwd_excess"] = data[col] - data.groupby("year")[col].transform("mean")
    return (
        data.groupby("decile")
        .agg(
            n=(col, "size"),
            mean_stretch=("stretch", "mean"),
            mean_fwd_real_cagr=(col, "mean"),
            mean_fwd_excess_vs_year=("fwd_excess", "mean"),
            share_negative=(col, lambda s: float((s < 0).mean())),
        )
        .reset_index()
    )


def sigma_scaling_artifact(obs: pd.DataFrame, horizon: int = 5) -> dict:
    """Quantify how much each stretch measure is contaminated by regression age.

    A clean stretch measure says how far a market is from its trend and nothing
    else. Both measures here fail that ideal somewhat, because early-sample
    fits are looser; the question is by how much, and the answer decides which
    one carries the headline.

    The diagnostic is ``corr(|measure|, months_of_history)``. If magnitude
    shrinks as the regression matures, the measure is partly reporting sample
    age. Dividing by residual sigma makes this markedly worse, because sigma
    from a short expanding window is small and inflates early values.

    A dispersion ratio (early sd over late sd) was tried first and does NOT
    separate the two measures (1.49 vs 1.52). It is still reported, labelled as
    non-discriminating, so nobody re-derives it and mistakes it for evidence.
    """
    col = f"fwd_{horizon}y"
    data = obs.dropna(subset=["stretch", "stretch_sigma", col]).copy()
    base_years = data["year"].value_counts(normalize=True)

    out = {}
    for measure in ("stretch", "stretch_sigma"):
        deciles = pd.qcut(data[measure], 10, labels=False, duplicates="drop") + 1
        tails = data[deciles.isin([1, 10])]
        tail_years = tails["year"].value_counts(normalize=True)
        aligned = tail_years.reindex(base_years.index, fill_value=0.0)
        out[measure] = {
            "corr_magnitude_with_history": float(
                np.corrcoef(data[measure].abs(), data["months_of_history"])[0, 1]
            ),
            "tail_year_concentration_tvd": float(0.5 * (aligned - base_years).abs().sum()),
            "tail_year_iqr": [
                float(tails["year"].quantile(0.25)),
                float(tails["year"].quantile(0.75)),
            ],
            "dispersion_ratio_early_over_late": float(
                data.loc[data["months_of_history"] <= 150, measure].std()
                / data.loc[data["months_of_history"] > 200, measure].std()
            ),
            "beta": regress_horizon(data, horizon, measure=measure, n_boot=200)["beta_per_sigma"],
        }
    out["contamination_ratio"] = float(
        abs(out["stretch_sigma"]["corr_magnitude_with_history"])
        / abs(out["stretch"]["corr_magnitude_with_history"])
    )
    out["note"] = (
        "corr_magnitude_with_history is the discriminating statistic: further from "
        "zero means the measure is more a report of sample age than of stretch. "
        "dispersion_ratio_early_over_late is reported but does NOT separate the two."
    )
    return out


def price_to_rent_stretch(horizon: int = 3, min_size_rank: int = 200) -> dict:
    """The price-to-rent version, at a 3-year horizon only.

    ZORI's 2015 start leaves under ten years of rent history, so a within-metro
    percentile is estimated on a short sample and only a 3-year forward window
    fits inside the data at all. Reported as suggestive, not as a headline.
    """
    panel = real_price_panel()
    panel = panel[(panel["size_rank"] <= min_size_rank)].dropna(subset=["real_rent"])
    frames = []
    for metro, grp in panel.groupby("metro"):
        grp = grp.sort_values("date").reset_index(drop=True)
        if len(grp) < 36 + 12 * horizon:
            continue
        ptr = grp["real_price"] / (12.0 * grp["real_rent"])
        # Expanding-window percentile: rank of today within history to date.
        pct = ptr.expanding(min_periods=36).apply(lambda s: (s.iloc[-1] >= s).mean(), raw=False)
        k = 12 * horizon
        fwd = (grp["real_price"].shift(-k) / grp["real_price"]) ** (1.0 / horizon) - 1.0
        frames.append(
            pd.DataFrame(
                {"metro": metro, "date": grp["date"], "ptr_pct": pct, "fwd": fwd}
            )
        )
    data = pd.concat(frames, ignore_index=True).dropna()
    data["year"] = data["date"].dt.year
    data = _demean_by(data, ["ptr_pct", "fwd"], "year")

    x = data["ptr_pct"].to_numpy(float)
    y = data["fwd"].to_numpy(float)
    beta = _slope(x, y)

    stats_ = _block_bootstrap(x, y, data["date"].to_numpy(), seed=20260811)
    beta_lo, beta_hi = stats_["ci"]

    return {
        "horizon_years": horizon,
        "n_observations": int(len(data)),
        "n_metros": int(data["metro"].nunique()),
        "beta_per_full_percentile": beta,
        "beta_ci_low": beta_lo,
        "beta_ci_high": beta_hi,
        "note": "expanding-window percentile on a <10y rent history; suggestive only",
    }


def run() -> dict:
    obs = build_observations()
    return {
        "n_observations": int(len(obs)),
        "n_metros": int(obs["metro"].nunique()),
        "horizons": [regress_horizon(obs, h) for h in HORIZONS],
        "horizons_sigma_measure": [
            regress_horizon(obs, h, measure="stretch_sigma") for h in HORIZONS
        ],
        "decile_table_5y": stretch_decile_table(obs, 5).to_dict(orient="records"),
        "sigma_scaling_artifact": sigma_scaling_artifact(obs),
        "year_absorption_sensitivity": year_absorption_sensitivity(obs),
        "price_to_rent_3y": price_to_rent_stretch(),
    }
