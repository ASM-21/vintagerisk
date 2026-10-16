"""Track 9: was the affordability collapse a price shock or a rate shock?

"Housing has never been less affordable" is usually argued with a price chart,
and just as often rebutted with a rate chart. Both are the same claim about the
wrong variable. What a buyer actually faces is the monthly payment required to
finance the median home, and that is a function of two things moving at once.

THE QUESTION: from 2003 to 2023, how much of the change in the required monthly
payment in each metro came from prices, how much from mortgage rates, and how
much from their interaction?

THE DENOMINATOR ARRIVED LATER. This track originally computed the payment alone
and refused the payment-to-income version, because no metro income series was
reachable and assuming one national wage growth rate would have imposed identical
wages on every metro. QCEW closed that gap, so the ratio is now computed properly
with local pay varying across metro and year, and the three-way decomposition
below includes wages as a factor in its own right.

METHOD. The required payment is

    payment(price, rate) = price * (1 - down) * r / (1 - (1 + r)^-n),  r = rate/12

Both arguments move, so the change between two dates does not split additively
on its own. This track reports an exact Shapley decomposition: average the two
orderings (price first then rate, rate first then price), which splits the
interaction evenly and is the unique attribution satisfying efficiency and
symmetry. A one-sided decomposition would let the analyst pick the answer by
choosing an order, and the size of that discretion is reported as
``interaction`` rather than hidden.

WHAT THIS IS NOT. Payment-to-income is the affordability measure; this is its
numerator. A metro where wages doubled is not made unaffordable by a payment that
doubled. Track 9 measures the numerator precisely and says nothing about the
ratio, and :func:`income_anchored_illustration` is explicitly labelled an
illustration rather than a finding for exactly that reason.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from .. import ingest


@dataclass(frozen=True)
class PaymentTerms:
    """Financing terms held fixed while prices and rates move."""

    down_payment: float = 0.20
    term_years: int = 30


def required_payment(price, annual_rate, terms: PaymentTerms | None = None):
    """Monthly principal-and-interest payment to finance ``price``.

    Vectorised over both arguments so a whole metro-month panel is one call.
    """
    terms = terms or PaymentTerms()
    price = np.asarray(price, dtype=float)
    annual_rate = np.asarray(annual_rate, dtype=float)
    loan = price * (1.0 - terms.down_payment)
    r = annual_rate / 12.0
    n = terms.term_years * 12
    with np.errstate(divide="ignore", invalid="ignore"):
        factor = np.where(r > 0, r / (1.0 - (1.0 + r) ** -n), 1.0 / n)
    return loan * factor


def payment_panel(min_size_rank: int = 200, terms: PaymentTerms | None = None) -> pd.DataFrame:
    """Metro-month prices, rates, and the payment they imply.

    Clipped to the mortgage-rate window (2003-01 to 2023-07) rather than
    extrapolating a rate into years the series does not cover.
    """
    terms = terms or PaymentTerms()
    panel = ingest.regular_panel()
    panel = panel[panel["size_rank"] <= min_size_rank].dropna(subset=["median_price"])
    rates = ingest.mortgage_rates()
    frame = panel.merge(rates, on="date", how="inner")
    frame["payment"] = required_payment(
        frame["median_price"].to_numpy(), frame["mortgage_rate"].to_numpy(), terms
    )
    return frame[
        ["region_id", "metro", "size_rank", "date", "median_price", "mortgage_rate", "payment"]
    ].sort_values(["region_id", "date"])


def shapley_decompose(
    price_0, rate_0, price_1, rate_1, terms: PaymentTerms | None = None
) -> dict:
    """Split the payment change between two dates into price and rate parts.

    Exact by construction: ``price_effect + rate_effect`` equals the total
    change, with the interaction term split evenly between them. ``interaction``
    is reported separately so a reader can see how much of the answer the
    attribution rule is responsible for.
    """
    terms = terms or PaymentTerms()
    p00 = required_payment(price_0, rate_0, terms)
    p10 = required_payment(price_1, rate_0, terms)
    p01 = required_payment(price_0, rate_1, terms)
    p11 = required_payment(price_1, rate_1, terms)

    # Ordering A: move price first. Ordering B: move rate first. Average them.
    price_effect = 0.5 * ((p10 - p00) + (p11 - p01))
    rate_effect = 0.5 * ((p01 - p00) + (p11 - p10))
    interaction = p11 - p00 - (p10 - p00) - (p01 - p00)
    return {
        "payment_start": p00,
        "payment_end": p11,
        "total_change": p11 - p00,
        "price_effect": price_effect,
        "rate_effect": rate_effect,
        "interaction": interaction,
    }


def decompose_window(start: str, end: str, min_size_rank: int = 200) -> pd.DataFrame:
    """Per-metro decomposition of the payment change between two months."""
    frame = payment_panel(min_size_rank)
    start_ts, end_ts = pd.Timestamp(start), pd.Timestamp(end)
    lo = frame[frame["date"] == start_ts].set_index("region_id")
    hi = frame[frame["date"] == end_ts].set_index("region_id")
    shared = lo.index.intersection(hi.index)
    if not len(shared):
        raise ValueError(f"no metros observed at both {start} and {end}")
    lo, hi = lo.loc[shared], hi.loc[shared]

    parts = shapley_decompose(
        lo["median_price"].to_numpy(),
        lo["mortgage_rate"].to_numpy(),
        hi["median_price"].to_numpy(),
        hi["mortgage_rate"].to_numpy(),
    )
    out = pd.DataFrame({"metro": lo["metro"].to_numpy(), **parts}, index=shared)
    out["price_share"] = out["price_effect"] / out["total_change"]
    out["rate_share"] = out["rate_effect"] / out["total_change"]
    out["pct_change"] = out["total_change"] / out["payment_start"]
    out.attrs["window"] = f"{start_ts:%Y-%m} to {end_ts:%Y-%m}"
    return out.reset_index(drop=True)


#: Windows chosen because each is a distinct macro episode rather than an
#: arbitrary slice: the bubble, the crash, the zero-rate decade, and the 2022
#: tightening.
WINDOWS = {
    "bubble_2003_2006": ("2003-06-30", "2006-06-30"),
    "crash_2006_2011": ("2006-06-30", "2011-06-30"),
    "zirp_2011_2021": ("2011-06-30", "2021-06-30"),
    "tightening_2021_2023": ("2021-06-30", "2023-06-30"),
    "full_2003_2023": ("2003-06-30", "2023-06-30"),
}


def episode_table() -> pd.DataFrame:
    """The decomposition across each macro episode, median across metros."""
    rows = []
    for name, (start, end) in WINDOWS.items():
        frame = decompose_window(start, end)
        rows.append(
            {
                "episode": name,
                "window": frame.attrs["window"],
                "n_metros": len(frame),
                "median_payment_start": float(frame["payment_start"].median()),
                "median_payment_end": float(frame["payment_end"].median()),
                "median_pct_change": float(frame["pct_change"].median()),
                "median_price_effect": float(frame["price_effect"].median()),
                "median_rate_effect": float(frame["rate_effect"].median()),
                "median_interaction": float(frame["interaction"].median()),
                "median_price_share": float(frame["price_share"].median()),
                "metros_where_rate_dominates": int(
                    (frame["rate_effect"].abs() > frame["price_effect"].abs()).sum()
                ),
            }
        )
    return pd.DataFrame(rows)


def rate_shock_dispersion(episode: str = "tightening_2021_2023") -> dict:
    """Does a rate shock hit every metro equally?

    A pure rate move is a national shock, so its payment effect should be nearly
    proportional to local price levels and its *share* of the total should be
    tight across metros. Where the share is dispersed, local prices were moving
    too, and calling the episode "a rate shock" hides real cross-metro variation.
    """
    start, end = WINDOWS[episode]
    frame = decompose_window(start, end)
    return {
        "episode": episode,
        "window": frame.attrs["window"],
        "n_metros": len(frame),
        "rate_share_median": float(frame["rate_share"].median()),
        "rate_share_p10_p90": [
            float(frame["rate_share"].quantile(0.10)),
            float(frame["rate_share"].quantile(0.90)),
        ],
        "pct_change_median": float(frame["pct_change"].median()),
        "pct_change_p10_p90": [
            float(frame["pct_change"].quantile(0.10)),
            float(frame["pct_change"].quantile(0.90)),
        ],
        "largest_increase": frame.nlargest(3, "pct_change")[["metro", "pct_change"]].to_dict(
            orient="records"
        ),
        "smallest_increase": frame.nsmallest(3, "pct_change")[["metro", "pct_change"]].to_dict(
            orient="records"
        ),
    }


def payment_vs_price_peak() -> dict:
    """Did the payment peak when prices did?

    If payments and prices peak in different months, then price indices and
    affordability are telling different stories, which is the whole reason this
    track exists.
    """
    frame = payment_panel()
    national = frame.groupby("date").agg(
        price=("median_price", "median"), payment=("payment", "median")
    )
    price_peak = national["price"].idxmax()
    payment_peak = national["payment"].idxmax()
    bubble = national.loc[:"2008-12-31"]
    return {
        "price_peak_month": f"{price_peak:%Y-%m}",
        "payment_peak_month": f"{payment_peak:%Y-%m}",
        "months_apart": int(abs((payment_peak.to_period("M") - price_peak.to_period("M")).n)),
        "bubble_era_price_peak": f"{bubble['price'].idxmax():%Y-%m}",
        "bubble_era_payment_peak": f"{bubble['payment'].idxmax():%Y-%m}",
        "payment_at_price_peak": float(national.loc[price_peak, "payment"]),
        "payment_at_payment_peak": float(national.loc[payment_peak, "payment"]),
    }


def wage_panel(min_size_rank: int = 200) -> pd.DataFrame:
    """Annual metro panel of price, rate, wage, and the affordability ratio.

    Replaces the assumed-national-income-growth illustration this track shipped
    with. QCEW gives average annual pay per covered worker varying across metro
    AND year, so the denominator now has real local variation instead of one
    imposed growth rate.

    The ratio is annual mortgage payment over average annual WAGE. It is not
    payment-to-household-income: the denominator is a mean per covered worker,
    not a median per household. That understates the burden on a typical
    household, and the metric is named payment-to-wage throughout so the
    difference is not lost downstream.
    """
    frame = payment_panel(min_size_rank)
    frame = frame[frame["date"].dt.month == 12].assign(year=lambda f: f["date"].dt.year)
    xw = ingest.crosswalk()[["region_id", "cbsa"]]
    wages = ingest.qcew_metro()[["cbsa", "year", "avg_annual_wage"]]
    frame = frame.merge(xw, on="region_id").merge(wages, on=["cbsa", "year"])
    frame["payment_to_wage"] = 12.0 * frame["payment"] / frame["avg_annual_wage"]
    return frame.sort_values(["region_id", "year"]).reset_index(drop=True)


_ORDERINGS = [
    ("price", "rate", "wage"),
    ("price", "wage", "rate"),
    ("rate", "price", "wage"),
    ("rate", "wage", "price"),
    ("wage", "price", "rate"),
    ("wage", "rate", "price"),
]


def shapley_decompose_ratio(
    price_0, rate_0, wage_0, price_1, rate_1, wage_1, terms: PaymentTerms | None = None
) -> dict:
    """Split the change in payment-to-wage into price, rate, and wage parts.

    Three moving factors, so the two-ordering average used for the payment
    decomposition is no longer enough: the exact Shapley value averages marginal
    contributions across all six orderings. The three effects sum to the total
    change by construction, which :mod:`tests.test_findings` asserts.
    """
    terms = terms or PaymentTerms()

    def ratio(state):
        return 12.0 * required_payment(state["price"], state["rate"], terms) / state["wage"]

    start = {"price": np.asarray(price_0, float), "rate": np.asarray(rate_0, float), "wage": np.asarray(wage_0, float)}
    end = {"price": np.asarray(price_1, float), "rate": np.asarray(rate_1, float), "wage": np.asarray(wage_1, float)}

    effects = {name: np.zeros_like(start["price"], dtype=float) for name in start}
    for ordering in _ORDERINGS:
        state = dict(start)
        current = ratio(state)
        for name in ordering:
            state = dict(state, **{name: end[name]})
            nxt = ratio(state)
            effects[name] = effects[name] + (nxt - current)
            current = nxt
    for name in effects:
        effects[name] = effects[name] / len(_ORDERINGS)

    return {
        "ratio_start": ratio(start),
        "ratio_end": ratio(end),
        "total_change": ratio(end) - ratio(start),
        "price_effect": effects["price"],
        "rate_effect": effects["rate"],
        "wage_effect": effects["wage"],
    }


#: Episodes for the ratio decomposition. Bounded by QCEW, which ends 2021.
RATIO_WINDOWS = {
    "bubble_2003_2006": (2003, 2006),
    "crash_2006_2011": (2006, 2011),
    "zirp_2011_2019": (2011, 2019),
    "tightening_2019_2021": (2019, 2021),
    "full_2003_2021": (2003, 2021),
}


def ratio_episode_table() -> pd.DataFrame:
    """Three-way decomposition of the affordability ratio, per episode."""
    frame = wage_panel()
    rows = []
    for name, (y0, y1) in RATIO_WINDOWS.items():
        lo = frame[frame["year"] == y0].set_index("region_id")
        hi = frame[frame["year"] == y1].set_index("region_id")
        shared = lo.index.intersection(hi.index)
        lo, hi = lo.loc[shared], hi.loc[shared]
        parts = shapley_decompose_ratio(
            lo["median_price"].to_numpy(),
            lo["mortgage_rate"].to_numpy(),
            lo["avg_annual_wage"].to_numpy(),
            hi["median_price"].to_numpy(),
            hi["mortgage_rate"].to_numpy(),
            hi["avg_annual_wage"].to_numpy(),
        )
        table = pd.DataFrame(parts)
        rows.append(
            {
                "episode": name,
                "window": f"{y0}-{y1}",
                "n_metros": len(shared),
                "ratio_start": float(table["ratio_start"].median()),
                "ratio_end": float(table["ratio_end"].median()),
                "price_effect": float(table["price_effect"].median()),
                "rate_effect": float(table["rate_effect"].median()),
                "wage_effect": float(table["wage_effect"].median()),
                "wage_offset_share": float(
                    -table["wage_effect"].median()
                    / (table["price_effect"].median() + table["rate_effect"].median())
                )
                if (table["price_effect"].median() + table["rate_effect"].median()) != 0
                else np.nan,
            }
        )
    return pd.DataFrame(rows)


def least_affordable_years() -> dict:
    """When was buying hardest, once wages are in the denominator?

    The payment-only view puts the peak at the latest date in the sample, because
    prices and rates both rose. Dividing by local pay is what turns a numerator
    into an affordability measure, and it can move the answer.
    """
    frame = wage_panel()
    by_year = frame.groupby("year").agg(
        ratio=("payment_to_wage", "median"), payment=("payment", "median")
    )
    return {
        "worst_year_by_ratio": int(by_year["ratio"].idxmax()),
        "worst_year_by_payment": int(by_year["payment"].idxmax()),
        "ratio_at_worst": float(by_year["ratio"].max()),
        "ratio_2006": float(by_year.loc[2006, "ratio"]),
        "ratio_2012": float(by_year.loc[2012, "ratio"]),
        "ratio_2021": float(by_year.loc[2021, "ratio"]),
        "series": {int(y): float(v) for y, v in by_year["ratio"].items()},
    }


def post_2021_bracket(wage_growth_range=(0.0, 0.03, 0.06)) -> dict:
    """Bound the 2023 affordability ratio, which QCEW cannot reach.

    The wage series ends in 2021, immediately before the largest payment shock in
    the sample. Reporting "2005 was less affordable than 2021" without this would
    be true and deeply misleading, because the sentence a reader hears is "less
    affordable than today" and 2021 is not today.

    No single wage path is assumed. The payment side is known through 2023-06, so
    the ratio is bracketed across a range of wage growth from zero to 6% a year,
    which comfortably spans anything plausible.
    """
    frame = payment_panel()
    wage = wage_panel()
    base_year = wage[wage["year"] == 2021].set_index("region_id")["avg_annual_wage"]
    end = frame[frame["date"] == pd.Timestamp("2023-06-30")].set_index("region_id")
    # Reference the observed peak year rather than a hardcoded one: restoring
    # Los Angeles to the sample moved the peak from 2005 to 2006, and a constant
    # here would have quietly compared against the wrong year.
    by_year = wage.groupby("year")["payment_to_wage"].median()
    peak_year = int(by_year.idxmax())
    peak_ratio = float(by_year.max())
    level_2021 = float(by_year.loc[2021])

    shared = base_year.index.intersection(end.index)
    out = {}
    for growth in wage_growth_range:
        projected = base_year.loc[shared] * (1.0 + growth) ** 2.0
        ratio = 12.0 * end.loc[shared, "payment"] / projected
        out[f"wage_growth_{growth:.0%}"] = float(ratio.median())
    # Rather than assert where 2023 lands, solve for the wage growth that would
    # put it exactly level with the 2005 peak. That turns a claim into a number a
    # reader can check against their own view of what wages did.
    from scipy import optimize

    def gap(growth: float) -> float:
        projected = base_year.loc[shared] * (1.0 + growth) ** 2.0
        return float((12.0 * end.loc[shared, "payment"] / projected).median() - peak_ratio)

    try:
        breakeven = float(optimize.brentq(gap, -0.10, 0.40))
    except ValueError:  # pragma: no cover
        breakeven = float("nan")

    return {
        "n_metros": int(len(shared)),
        "peak_year": peak_year,
        "ratio_at_peak": peak_ratio,
        "ratio_2021": level_2021,
        "ratio_2023_bracket": out,
        "breakeven_wage_growth_vs_peak": breakeven,
        "note": (
            "wages are projected from 2021 because QCEW ends there; the payment "
            f"side is observed. 2023 matches the {peak_year} peak only if wages grew "
            f"about {breakeven:.1%} a year over 2021-2023, and sits above it for "
            f"anything slower. So the {peak_year}-was-worse reading holds only under "
            "wage growth at the very top of the plausible range."
        ),
    }


def run() -> dict:
    episodes = episode_table()
    return {
        "terms": {"down_payment": PaymentTerms().down_payment, "term_years": PaymentTerms().term_years},
        "episodes": episodes.to_dict(orient="records"),
        "tightening_dispersion": rate_shock_dispersion(),
        "bubble_dispersion": rate_shock_dispersion("bubble_2003_2006"),
        "peaks": payment_vs_price_peak(),
        "ratio_episodes": ratio_episode_table().to_dict(orient="records"),
        "least_affordable": least_affordable_years(),
        "post_2021_bracket": post_2021_bracket(),
        "caveat": "the ratio denominator is QCEW average pay per covered worker, "
        "a mean per worker rather than a median per household, so it understates "
        "the burden on a typical household",
    }
