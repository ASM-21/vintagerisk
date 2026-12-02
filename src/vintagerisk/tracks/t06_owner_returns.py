"""Track 6: is a house a good investment, metro by metro, against 60/40?

The national "housing returns X%" number hides the thing that actually decides
the answer, which is that you do not buy the national housing market. You buy one
metro, with five-to-one leverage at closing, and you cannot diversify it. This
track keeps the comparison at the metro level and reports the leverage explicitly
rather than folding it into a single return figure.

THREE RETURNS are computed over the same window for every metro:

  UNLEVERED HOUSING. Price appreciation plus net rental yield (market rent less
  property tax, maintenance, and insurance, all taken from the shared
  :class:`BuyRentAssumptions`), which is what the asset itself
  earns. This is the number comparable to an index fund.

  LEVERED OWNER EQUITY. The compound growth of the buyer's actual cash, using
  track 2's simulation: down payment plus closing costs in, terminal equity out.
  This is the number people mean when they say their house made them money.

  60/40 BENCHMARK. Monthly-rebalanced 60% US equity, 40% ten-year Treasury from
  Shiller's series, over the identical months.

RISK ADJUSTMENT is where honesty costs the most. ZHVI is a smoothed index of a
model's output, not a series of transaction prices, and smoothing suppresses
measured volatility. Comparing its standard deviation to the S&P's would flatter
housing badly. The volatility numbers here are reported with that stated, and the
Sharpe-style ratios are labelled as upper bounds on housing's true risk-adjusted
performance rather than as estimates of it.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from .. import ingest
from .t02_rent_vs_buy import BuyRentAssumptions, simulate

START = "2015-06-30"


def benchmark_6040(dates: pd.DatetimeIndex, equity_weight: float = 0.60) -> pd.Series:
    """Monthly-rebalanced 60/40 nominal total return over ``dates``."""
    mkt = ingest.market_returns().set_index("date")
    window = mkt.reindex(dates).dropna(subset=["equity_return", "bond_return"])
    blended = equity_weight * window["equity_return"] + (1 - equity_weight) * window["bond_return"]
    return blended


def metro_returns(
    start: str = START,
    min_size_rank: int = 200,
    assume: BuyRentAssumptions | None = None,
    min_months: int = 96,
) -> pd.DataFrame:
    """Unlevered and levered housing returns per metro, plus volatility."""
    assume = assume or BuyRentAssumptions()
    panel = ingest.regular_panel()
    panel = panel[(panel["size_rank"] <= min_size_rank)].dropna(
        subset=["median_price", "median_rent"]
    )
    rates = ingest.mortgage_rates().set_index("date")["mortgage_rate"]
    start_ts = pd.Timestamp(start)
    rate = float(rates.loc[start_ts])

    rows = []
    for metro, grp in panel.groupby("metro"):
        held = grp[grp["date"] >= start_ts].sort_values("date")
        # Same guard as t02.simulate_cohort: a metro whose record begins after
        # ``start`` cannot be bought at ``start`` and is not in this cohort.
        if held.empty or held["date"].iloc[0] != start_ts or len(held) < min_months:
            continue
        price = held["median_price"].to_numpy(float)
        rent = held["median_rent"].to_numpy(float)
        years = len(held) / 12.0

        # Unlevered monthly total return: capital gain + net rent, on value.
        # Carry comes from the assumptions, not a constant maintained in
        # parallel. A hardcoded 0.026 here happened to equal the track 2 default
        # and silently ignored every override, so the unlevered return did not
        # respond to changing maintenance or tax at all while the levered one did.
        net_rent = rent - price * assume.monthly_carry()
        monthly = np.empty(len(price) - 1)
        monthly = (price[1:] - price[:-1] + net_rent[1:]) / price[:-1]

        sim = simulate(price, rent, rate, assume)
        initial_cash = price[0] * (assume.down_payment + assume.closing_cost_buy)
        terminal_equity = float(sim["owner_equity"].iloc[-1])

        # Terminal equity can be negative: a buyer who sells soon after purchase
        # pays 6% selling cost against ~20% equity, so a modest price fall puts
        # them underwater. A CAGR is undefined there, and raising a negative
        # number to a fractional power silently yields NaN. Flag it instead.
        underwater = terminal_equity <= 0
        levered_cagr = (
            np.nan if underwater else (terminal_equity / initial_cash) ** (1 / years) - 1.0
        )

        rows.append(
            {
                "metro": metro,
                "size_rank": int(held["size_rank"].iloc[0]),
                "years": years,
                "price_cagr": (price[-1] / price[0]) ** (1 / years) - 1.0,
                "net_rental_yield": float(np.mean(net_rent * 12.0 / price)),
                "unlevered_cagr": float((1 + monthly).prod() ** (1 / years) - 1.0),
                "levered_equity_cagr": levered_cagr,
                "terminal_equity": terminal_equity,
                "underwater_at_exit": bool(underwater),
                "leverage_at_entry": 1.0 / assume.down_payment,
                "unlevered_vol": float(monthly.std(ddof=1) * np.sqrt(12)),
                "max_drawdown": float(_max_drawdown(price)),
            }
        )
    out = pd.DataFrame(rows).sort_values("levered_equity_cagr", ascending=False)
    out.attrs["n_underwater"] = int(out["underwater_at_exit"].sum())
    out.attrs["mortgage_rate"] = rate
    out.attrs["start"] = start
    return out.reset_index(drop=True)


def _max_drawdown(series: np.ndarray) -> float:
    peak = np.maximum.accumulate(series)
    return float((series / peak - 1.0).min())


def run(start: str = START, min_months: int = 96) -> dict:
    metros = metro_returns(start=start, min_months=min_months)
    panel = ingest.regular_panel()
    dates = pd.DatetimeIndex(
        sorted(panel.loc[panel["date"] >= pd.Timestamp(start), "date"].unique())
    )
    bench = benchmark_6040(dates)
    years = len(bench) / 12.0
    bench_cagr = float((1 + bench).prod() ** (1 / years) - 1.0)
    bench_vol = float(bench.std(ddof=1) * np.sqrt(12))

    beat_unlevered = float((metros["unlevered_cagr"] > bench_cagr).mean())
    beat_levered = float((metros["levered_equity_cagr"] > bench_cagr).mean())

    return {
        "window": f"{start} to {dates.max():%Y-%m}",
        "years": years,
        "mortgage_rate_at_entry": metros.attrs["mortgage_rate"],
        "benchmark_6040_cagr": bench_cagr,
        "benchmark_6040_vol": bench_vol,
        "median_unlevered_cagr": float(metros["unlevered_cagr"].median()),
        "median_levered_equity_cagr": float(metros["levered_equity_cagr"].median()),
        "share_metros_beating_6040_levered_or_underwater": float(
            ((metros["levered_equity_cagr"] > bench_cagr) & ~metros["underwater_at_exit"]).mean()
        ),
        "median_unlevered_vol": float(metros["unlevered_vol"].median()),
        "share_metros_beating_6040_unlevered": beat_unlevered,
        "share_metros_beating_6040_levered": beat_levered,
        "spread_p10_p90_levered": [
            float(metros["levered_equity_cagr"].quantile(0.10)),
            float(metros["levered_equity_cagr"].quantile(0.90)),
        ],
        "n_metros": len(metros),
        "n_underwater_at_exit": int(metros["underwater_at_exit"].sum()),
        "top5": metros.head(5)[["metro", "levered_equity_cagr", "unlevered_cagr"]].to_dict(
            orient="records"
        ),
        "bottom5": metros.tail(5)[["metro", "levered_equity_cagr", "unlevered_cagr"]].to_dict(
            orient="records"
        ),
        "volatility_caveat": (
            "ZHVI is a smoothed model output, not transaction prices, so "
            f"the median measured housing volatility of {metros['unlevered_vol'].median():.1%} "
            "is a lower bound and the implied risk-adjusted advantage is an upper bound"
        ),
    }
