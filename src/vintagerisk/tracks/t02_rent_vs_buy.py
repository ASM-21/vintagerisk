"""Track 2: does buying below 15x annual rent actually pay off?

ORIGINAL QUESTION was the historical breakeven holding period by metro and
decade. That is not answerable from reachable data: Zillow's rent index (ZORI)
begins 2015-01, so there is exactly one rent era in the record and no way to
compare the 1990s to the 2010s. Inventing pre-2015 rents from price series would
manufacture the very relationship the track is supposed to test.

WHAT IS ANSWERED INSTEAD is the sharper cross-sectional version, which is where
the folk rule actually lives: for a buyer at a given start month, does the
price-to-rent multiple at purchase predict the realized owner-minus-renter
advantage over the following years? "Buy under 15x annual rent" is a claim about
exactly this mapping, and it is falsifiable on 2015-2024 data.

METHOD. For each metro and start month, simulate two people with identical
housing consumption:

  OWNER puts ``down_payment`` down, finances the rest at the prevailing 30-year
  fixed rate, and pays interest, property tax, maintenance, and insurance. At the
  horizon they sell, pay selling costs, and retire the remaining balance.

  RENTER pays the metro's ZORI rent each month and invests both the down payment
  and any month where the owner's outlay exceeded theirs, at ``invest_return``.
  Months where the renter pays more than the owner are a *drag* on the renter,
  handled symmetrically by withdrawing from the portfolio.

The advantage is (owner terminal equity) - (renter terminal portfolio). Every
assumption is a named parameter on :class:`BuyRentAssumptions`, never a literal
in the body, so a reader can move one and see the whole table move.

TAX TREATMENT is deliberately declared and simple: no mortgage interest
deduction, no capital gains exclusion, no rent deduction. Post-2017 standard
deduction levels mean the mortgage interest deduction is irrelevant to the large
majority of buyers, and modelling it would require household income the panel
does not have. This biases the comparison mildly against owning; it is stated
here, tested in track 7, and must not be quietly forgotten downstream.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from .. import ingest
from .. import panelmath as pm


@dataclass(frozen=True)
class BuyRentAssumptions:
    """Every lever in the owner-vs-renter comparison, in one place."""

    down_payment: float = 0.20
    closing_cost_buy: float = 0.02  # of purchase price
    closing_cost_sell: float = 0.06  # agent commission + transfer, of sale price
    property_tax: float = 0.011  # annual, of current value
    maintenance: float = 0.01  # annual, of current value
    insurance: float = 0.005  # annual, of current value
    invest_return: float = 0.07  # renter's nominal annual portfolio return
    # There is deliberately no rent-growth assumption. Rents are always the
    # realized series; a `rent_growth_from_data` flag once sat here, was never
    # read by anything, and read as though an alternative existed.
    term_years: int = 30
    interest_deduction_rate: float = 0.0  # marginal rate applied to mortgage interest

    def monthly_carry(self) -> float:
        return (self.property_tax + self.maintenance + self.insurance) / 12.0


def amortization(principal: float, annual_rate: float, term_years: int) -> tuple[float, np.ndarray]:
    """Level monthly payment and the balance path for a fixed-rate mortgage."""
    n = term_years * 12
    r = annual_rate / 12.0
    if r <= 0:
        payment = principal / n
        balance = principal - payment * np.arange(1, n + 1)
    else:
        payment = principal * r / (1.0 - (1.0 + r) ** -n)
        growth = (1.0 + r) ** np.arange(1, n + 1)
        balance = principal * growth - payment * (growth - 1.0) / r
    return float(payment), np.maximum(balance, 0.0)


def simulate(
    prices: np.ndarray,
    rents: np.ndarray,
    mortgage_rate: float,
    assume: BuyRentAssumptions,
) -> pd.DataFrame:
    """Month-by-month owner and renter wealth from a single purchase date.

    ``prices`` and ``rents`` are aligned monthly arrays starting at the purchase
    month. Returns one row per month held, with the owner's equity, the renter's
    portfolio, and their difference.
    """
    n = len(prices)
    if n < 2 or len(rents) != n:
        raise ValueError("prices and rents must be aligned and at least 2 months long")

    price0 = prices[0]
    loan = price0 * (1.0 - assume.down_payment)
    payment, balance = amortization(loan, mortgage_rate, assume.term_years)
    balance = balance[:n]

    prev_balance = np.concatenate([[loan], balance[:-1]])
    interest = prev_balance * mortgage_rate / 12.0
    principal_paid = np.maximum(payment - interest, 0.0)
    carry = prices * assume.monthly_carry()
    owner_outlay = interest + principal_paid + carry
    if assume.interest_deduction_rate:
        # Deduct the tax value of mortgage interest from the owner's outlay,
        # which correspondingly reduces what the renter has left to invest.
        owner_outlay = owner_outlay - interest * assume.interest_deduction_rate

    # The owner's up-front cash is the renter's starting portfolio, so both
    # people begin with identical net worth.
    initial_cash = price0 * (assume.down_payment + assume.closing_cost_buy)

    monthly_invest = (1.0 + assume.invest_return) ** (1.0 / 12.0) - 1.0
    # Flow is positive when owning costs more than renting, so the renter invests
    # the difference; negative months are withdrawals, handled symmetrically.
    portfolio = pm.compound_with_flows(initial_cash, monthly_invest, owner_outlay - rents)

    owner_equity = prices * (1.0 - assume.closing_cost_sell) - balance

    return pd.DataFrame(
        {
            "month": np.arange(1, n + 1),
            "price": prices,
            "rent": rents,
            "owner_equity": owner_equity,
            "renter_portfolio": portfolio,
            "advantage": owner_equity - portfolio,
        }
    )


def simulate_cohort(
    frame: pd.DataFrame,
    start: pd.Timestamp,
    *,
    price_col: str = "median_price",
    rent_col: str = "median_rent",
    assume: BuyRentAssumptions,
    mortgage_rate: float,
    min_months: int,
    max_months: int | None = None,
    rent_growth_bias: float = 0.0,
    bias_mask_col: str | None = None,
) -> pd.DataFrame:
    """Run :func:`simulate` for every metro in ``frame`` from one purchase date.

    Tracks 2 and 8 previously carried near-identical copies of this loop, which
    meant a fix to one silently left the other on the old behaviour. They now
    share it, and the differences between them are expressed as arguments:
    track 8 caps the holding period so cohorts are comparable, and can bias the
    pre-2015 rent path to stress the FMR growth assumption.
    """
    rows = []
    for metro, grp in frame.groupby("metro"):
        held = grp[grp["date"] >= start].sort_values("date")
        # The purchase month itself must be observed. Without this check a metro
        # whose price or rent record begins AFTER the cohort date was silently
        # simulated from its first available month instead: North Port entered
        # the "2006" crash cohort as a June 2011 purchase, and seven other late
        # starters joined it. Later buyers did better, so the error inflated the
        # 2006 owner win rate. A metro that cannot be bought at ``start`` is not
        # in that cohort.
        if held.empty or held["date"].iloc[0] != start:
            continue
        if max_months is not None:
            held = held.head(max_months)
        if len(held) < min_months:
            continue
        prices = held[price_col].to_numpy(float)
        rents = held[rent_col].to_numpy(float)
        if rent_growth_bias and bias_mask_col:
            mask = held[bias_mask_col].to_numpy()
            elapsed = np.arange(len(rents)) / 12.0
            rents = rents * np.where(mask, (1.0 + rent_growth_bias) ** elapsed, 1.0)

        sim = simulate(prices, rents, mortgage_rate, assume)
        crossed = sim.loc[sim["advantage"] > 0, "month"]
        rows.append(
            {
                "metro": metro,
                "size_rank": int(held["size_rank"].iloc[0]),
                "months_held": len(sim),
                "price_to_rent_at_purchase": prices[0] / (12.0 * rents[0]),
                "price_at_purchase": prices[0],
                "price_drawdown": float(prices.min() / prices[0] - 1.0),
                "price_cagr": (prices[-1] / prices[0]) ** (12.0 / len(sim)) - 1.0,
                "rent_cagr": (rents[-1] / rents[0]) ** (12.0 / len(sim)) - 1.0,
                "breakeven_month": float(crossed.iloc[0]) if len(crossed) else np.nan,
                "months_underwater": int((sim["owner_equity"] <= 0).sum()),
                "final_advantage": float(sim["advantage"].iloc[-1]),
                "final_advantage_pct_of_price": float(sim["advantage"].iloc[-1] / prices[0]),
                "owner_won": bool(sim["advantage"].iloc[-1] > 0),
            }
        )
    if not rows:
        return pd.DataFrame(columns=_COHORT_COLUMNS)
    return pd.DataFrame(rows).sort_values("price_to_rent_at_purchase").reset_index(drop=True)


_COHORT_COLUMNS = [
    "metro",
    "size_rank",
    "months_held",
    "price_to_rent_at_purchase",
    "price_at_purchase",
    "price_drawdown",
    "price_cagr",
    "rent_cagr",
    "breakeven_month",
    "months_underwater",
    "final_advantage",
    "final_advantage_pct_of_price",
    "owner_won",
]


def _metro_series(panel: pd.DataFrame) -> dict[str, pd.DataFrame]:
    both = panel.dropna(subset=["median_price", "median_rent"])
    return {metro: grp.sort_values("date") for metro, grp in both.groupby("metro")}


def cohort_outcomes(
    start: str = "2015-06-30",
    min_months: int = 96,
    assume: BuyRentAssumptions | None = None,
    min_size_rank: int = 200,
) -> pd.DataFrame:
    """Realized owner-vs-renter outcome for every metro buying at ``start``.

    Restricted to the ``min_size_rank`` largest metros, where both indices are
    dense and the crosswalk is reliable. The mortgage rate is the prevailing
    30-year fixed in the purchase month; buyers who purchase after MORTGAGE30US
    ends (2023-07) are excluded rather than given an assumed rate.
    """
    assume = assume or BuyRentAssumptions()
    panel = ingest.regular_panel()
    panel = panel[panel["size_rank"] <= min_size_rank]
    rates = ingest.mortgage_rates().set_index("date")["mortgage_rate"]
    start_ts = pd.Timestamp(start)
    if start_ts not in rates.index:
        raise ValueError(
            f"no mortgage rate for {start}; series covers {rates.index.min():%Y-%m} "
            f"to {rates.index.max():%Y-%m}"
        )
    rate = float(rates.loc[start_ts])

    usable = panel.dropna(subset=["median_price", "median_rent"])
    out = simulate_cohort(
        usable, start_ts, assume=assume, mortgage_rate=rate, min_months=min_months
    )
    out.attrs["mortgage_rate"] = rate
    out.attrs["start"] = start
    return out


def heuristic_test(outcomes: pd.DataFrame, threshold: float = 15.0) -> dict:
    """Does the 15x rule separate winners from losers?

    Reports the rank correlation between the multiple at purchase and the
    realized advantage, plus the win rate on each side of ``threshold``. A rule
    that works should show a clearly negative correlation (cheap relative to
    rent implies better outcome) and a large win-rate gap.
    """
    from scipy import stats

    x = outcomes["price_to_rent_at_purchase"].to_numpy(float)
    y = outcomes["final_advantage_pct_of_price"].to_numpy(float)
    rho, pval = stats.spearmanr(x, y)

    cheap = outcomes[outcomes["price_to_rent_at_purchase"] < threshold]
    dear = outcomes[outcomes["price_to_rent_at_purchase"] >= threshold]
    return {
        "n_metros": len(outcomes),
        "threshold": threshold,
        "spearman_rho": float(rho),
        "p_value": float(pval),
        "n_below_threshold": len(cheap),
        "n_at_or_above": len(dear),
        "win_rate_below": float(cheap["owner_won"].mean()) if len(cheap) else np.nan,
        "win_rate_at_or_above": float(dear["owner_won"].mean()) if len(dear) else np.nan,
        "median_advantage_below": float(cheap["final_advantage_pct_of_price"].median())
        if len(cheap)
        else np.nan,
        "median_advantage_at_or_above": float(dear["final_advantage_pct_of_price"].median())
        if len(dear)
        else np.nan,
        "overall_win_rate": float(outcomes["owner_won"].mean()),
        "median_breakeven_month": float(outcomes["breakeven_month"].median()),
        "never_broke_even": int(outcomes["breakeven_month"].isna().sum()),
    }


def sensitivity(start: str = "2015-06-30") -> pd.DataFrame:
    """Re-run the cohort under alternative assumptions, one lever at a time."""
    base = BuyRentAssumptions()
    variants = {
        "base": base,
        "down_10pct": BuyRentAssumptions(down_payment=0.10),
        "down_100pct_cash": BuyRentAssumptions(down_payment=1.00),
        "invest_return_5pct": BuyRentAssumptions(invest_return=0.05),
        "invest_return_9pct": BuyRentAssumptions(invest_return=0.09),
        "maintenance_2pct": BuyRentAssumptions(maintenance=0.02),
        "sell_cost_3pct": BuyRentAssumptions(closing_cost_sell=0.03),
        "interest_deduction_24pct": BuyRentAssumptions(interest_deduction_rate=0.24),
    }
    rows = []
    for name, assume in variants.items():
        out = cohort_outcomes(start=start, assume=assume)
        stats_ = heuristic_test(out)
        rows.append(
            {
                "variant": name,
                "overall_win_rate": stats_["overall_win_rate"],
                "spearman_rho": stats_["spearman_rho"],
                "win_rate_below_15x": stats_["win_rate_below"],
                "win_rate_at_or_above_15x": stats_["win_rate_at_or_above"],
                "median_advantage_pct": float(out["final_advantage_pct_of_price"].median()),
            }
        )
    return pd.DataFrame(rows)


def start_date_grid(
    starts=("2015-06-30", "2017-06-30", "2019-06-30", "2021-06-30", "2022-06-30"),
    min_months: int = 24,
) -> pd.DataFrame:
    """The same test run from several entry dates.

    The 2015 cohort bought at a 3.98% mortgage rate and rode the largest US
    price run in forty years, so its win rate says more about the regime than
    about the rule. Running the grid is what keeps track 2 from reporting a
    boom as a law.
    """
    rows = []
    for start in starts:
        out = cohort_outcomes(start=start, min_months=min_months)
        stats_ = heuristic_test(out)
        rows.append(
            {
                "start": start,
                "mortgage_rate": out.attrs["mortgage_rate"],
                "months_held": int(out["months_held"].median()),
                "n_metros": len(out),
                "overall_win_rate": stats_["overall_win_rate"],
                "median_advantage_pct": float(out["final_advantage_pct_of_price"].median()),
                "spearman_rho": stats_["spearman_rho"],
                "win_rate_below_15x": stats_["win_rate_below"],
                "win_rate_at_or_above_15x": stats_["win_rate_at_or_above"],
            }
        )
    return pd.DataFrame(rows)


def run() -> dict:
    """Track 2 headline results."""
    outcomes = cohort_outcomes()
    stats_ = heuristic_test(outcomes)
    sens = sensitivity()
    return {
        "start": outcomes.attrs["start"],
        "mortgage_rate_at_purchase": outcomes.attrs["mortgage_rate"],
        "heuristic": stats_,
        "sensitivity": sens.to_dict(orient="records"),
        "start_grid": start_date_grid().to_dict(orient="records"),
        "best_metros": outcomes.nlargest(5, "final_advantage_pct_of_price")[
            ["metro", "price_to_rent_at_purchase", "final_advantage_pct_of_price"]
        ].to_dict(orient="records"),
        "worst_metros": outcomes.nsmallest(5, "final_advantage_pct_of_price")[
            ["metro", "price_to_rent_at_purchase", "final_advantage_pct_of_price"]
        ].to_dict(orient="records"),
    }
