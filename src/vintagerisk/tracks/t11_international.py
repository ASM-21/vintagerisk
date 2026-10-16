"""Track 11: do the surviving findings hold outside the US, and outside 2000-2024?

Every result in this repo rests on a US panel that begins in 2000. The synthesis
found that levels are regime-dependent and the composition attack found that even
the coefficients move with the sample, so the obvious question is whether
anything here is a fact about housing or a fact about one country in one quarter
century. The US data cannot answer that. Twenty-five years contains one boom, one
bust, and one boom.

The Jorda-Schularick-Taylor Macrohistory Database supplies 16 countries with
usable rental yields from 1870 to 2015: two world wars, the Depression, the
post-war reconstruction booms, the 1970s inflation, and the 2000s bubble. It is
annual and national rather than monthly and metro, so it cannot replicate the
detail of the US work; what it can do is test the two claims that survived
everything else.

THE TWO CLAIMS TESTED

  MEAN REVERSION AT TEN YEARS. A market stretched above its own long-run trend
  grows more slowly over the following decade. This is the only finding that
  survived regime, composition, and specification attacks on US data.

  THE PRICE-TO-RENT MULTIPLE AS A VALUATION SIGNAL. Track 8 found it separated
  winners from losers enormously in a falling market and barely at all in a
  rising one.

METHOD MATCHES THE US WORK deliberately, including its defensive choices:
deviation from an expanding-window trend so nothing sees its own future, and
block bootstrap inference. The block here is the country, of which there are only
16, so intervals are wide and honestly so. A year-blocked version is reported
alongside, because countries move together within a year and neither blocking
choice is obviously right.

WHAT THIS CANNOT DO. National indices average away the metro variation that most
of this repo is about, wartime years are interpolated in several countries, and
index methodology differs across sources and eras. A disagreement with the US
result would not settle anything on its own; agreement across 145 years and 16
countries is worth more than agreement across 24 years and one.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from .. import ingest
from .. import panelmath as pm

MIN_HISTORY_YEARS = 20
HORIZONS = (5, 10)


def country_panel(min_history: int = MIN_HISTORY_YEARS) -> pd.DataFrame:
    """Per-country real price, its expanding-window trend deviation, forward growth."""
    panel = ingest.jst_panel().dropna(subset=["real_house_price"])
    frames = []
    for country, grp in panel.groupby("country"):
        grp = grp.sort_values("year").reset_index(drop=True)
        if len(grp) < min_history + max(HORIZONS):
            continue
        log_price = np.log(grp["real_house_price"].to_numpy(float))
        # Same expanding log-linear trend as track 3: at each year the fit uses
        # only that year and earlier, so nothing sees its own future.
        log_gap, sigma_gap, _ = _expanding_gap(log_price, min_history)
        out = pd.DataFrame(
            {
                "country": country,
                "year": grp["year"].to_numpy(int),
                "real_house_price": grp["real_house_price"].to_numpy(float),
                "price_to_rent": grp["price_to_rent"].to_numpy(float),
                "stretch": log_gap,
                "stretch_sigma": sigma_gap,
            }
        )
        for horizon in HORIZONS:
            future = grp["real_house_price"].shift(-horizon).to_numpy(float)
            out[f"fwd_{horizon}y"] = (
                future / grp["real_house_price"].to_numpy(float)
            ) ** (1.0 / horizon) - 1.0
        frames.append(out)
    return pd.concat(frames, ignore_index=True)


def _expanding_gap(log_price: np.ndarray, min_history: int):
    """Vectorised expanding-window trend deviation, annual version of track 3's."""
    n = len(log_price)
    t = np.arange(n, dtype=float)
    count = t + 1.0
    sum_t, sum_y = np.cumsum(t), np.cumsum(log_price)
    sum_tt, sum_ty = np.cumsum(t * t), np.cumsum(t * log_price)
    sum_yy = np.cumsum(log_price * log_price)
    denom = count * sum_tt - sum_t**2
    with np.errstate(invalid="ignore", divide="ignore"):
        slope = (count * sum_ty - sum_t * sum_y) / denom
        intercept = (sum_y - slope * sum_t) / count
        log_gap = log_price - (intercept + slope * t)
        rss = sum_yy - intercept * sum_y - slope * sum_ty
        sigma = np.sqrt(np.maximum(rss, 0.0) / np.maximum(count - 2.0, 1.0))
        sigma_gap = log_gap / sigma
    for arr in (log_gap, sigma_gap):
        arr[: min_history - 1] = np.nan
        arr[~np.isfinite(arr)] = np.nan
    return log_gap, sigma_gap, slope


def _demean_by_year(frame: pd.DataFrame, columns) -> pd.DataFrame:
    out = frame.copy()
    for column in columns:
        out[column] = out[column] - out.groupby("year")[column].transform("mean")
    return out


def reversion(
    frame: pd.DataFrame, horizon: int, block: str = "country", n_boot: int = 2000
) -> dict:
    """Forward real growth on trend deviation, year effects absorbed.

    ``block`` selects the bootstrap unit. Countries move together within a year,
    so a year block treats the global cycle as the dependent thing; a country
    block treats each country's history as the dependent thing. There are only 16
    countries, so that version is deliberately conservative.
    """
    column = f"fwd_{horizon}y"
    data = frame.dropna(subset=["stretch", column])[["country", "year", "stretch", column]].copy()
    absorbed = _demean_by_year(data, ["stretch", column])
    x = absorbed["stretch"].to_numpy(float)
    y = absorbed[column].to_numpy(float)
    beta = pm.simple_slope(x, y)
    boot = pm.block_bootstrap(x, y, data[block].to_numpy(), n_boot=n_boot, seed=20260820)
    return {
        "horizon_years": horizon,
        "block": block,
        "beta": beta,
        "ci_low": float(boot.ci_low[0]),
        "ci_high": float(boot.ci_high[0]),
        "n_observations": int(len(data)),
        "n_countries": int(data["country"].nunique()),
        "n_blocks": boot.n_blocks,
        "years": f"{int(data['year'].min())}-{int(data['year'].max())}",
        "r_squared": float(np.corrcoef(x, y)[0, 1] ** 2),
    }


def era_split(frame: pd.DataFrame, horizon: int = 10, n_boot: int = 2000) -> dict:
    """Does reversion hold before and after 1950 separately?

    The US panel has one era. This has several, which is the point of the track.
    """
    eras = {
        "pre_1950": frame[frame["year"] < 1950],
        "post_1950": frame[frame["year"] >= 1950],
        "post_1970": frame[frame["year"] >= 1970],
    }
    out = {}
    for name, subset in eras.items():
        usable = subset.dropna(subset=["stretch", f"fwd_{horizon}y"])
        if len(usable) < 150:
            continue
        out[name] = reversion(subset, horizon, n_boot=n_boot)
    return out


def price_to_rent_history() -> dict:
    """What the multiple has actually been, across 16 countries and 145 years.

    The "buy under 15x annual rent" rule is quoted as though 15 were a natural
    constant. It is not: the cross-country median has drifted upward for a
    century, so the same threshold has meant very different things over time.
    """
    panel = ingest.jst_panel().dropna(subset=["price_to_rent"])
    by_decade = panel.groupby(panel["year"] // 10 * 10)["price_to_rent"].median()
    by_country = panel.groupby("country")["price_to_rent"].median().sort_values()
    recent = panel[panel["year"] >= 2000]["price_to_rent"]
    early = panel[panel["year"] < 1950]["price_to_rent"]
    return {
        "n_observations": int(len(panel)),
        "n_countries": int(panel["country"].nunique()),
        "years": f"{int(panel['year'].min())}-{int(panel['year'].max())}",
        "median": float(panel["price_to_rent"].median()),
        "p10_p90": [
            float(panel["price_to_rent"].quantile(0.10)),
            float(panel["price_to_rent"].quantile(0.90)),
        ],
        "median_by_decade": {int(y): float(v) for y, v in by_decade.items()},
        "median_pre_1950": float(early.median()),
        "median_since_2000": float(recent.median()),
        "share_below_15x_pre_1950": float((early < 15).mean()),
        "share_below_15x_since_2000": float((recent < 15).mean()),
        "cheapest_countries": by_country.head(3).round(1).to_dict(),
        "dearest_countries": by_country.tail(3).round(1).to_dict(),
    }


def run(n_boot: int = 2000) -> dict:
    frame = country_panel()
    return {
        "n_countries": int(frame["country"].nunique()),
        "years": f"{int(frame['year'].min())}-{int(frame['year'].max())}",
        "reversion_country_blocked": [reversion(frame, h, n_boot=n_boot) for h in HORIZONS],
        "reversion_year_blocked": [
            reversion(frame, h, block="year", n_boot=n_boot) for h in HORIZONS
        ],
        "era_split_10y": era_split(frame, n_boot=n_boot),
        "price_to_rent_history": price_to_rent_history(),
        "caveat": "annual national indices, not monthly metro ones; wartime years "
        "are interpolated in several countries and index methodology differs "
        "across eras, so this tests direction rather than magnitude",
    }
