"""Tests for the statistical machinery, independent of the housing data.

The point of these is that the vectorised implementations must equal the obvious
slow ones. A cumulative-sum trick that is subtly wrong would produce plausible
coefficients forever without any test on the housing panel ever noticing.
"""

import numpy as np
import pandas as pd
import pytest

from vintagerisk.tracks import t03_stretch_reversion as t03


def test_expanding_trend_matches_naive_polyfit():
    rng = np.random.default_rng(7)
    y = np.cumsum(rng.normal(0.004, 0.01, 240)) + 12.0
    log_gap, sigma_gap, slope = t03.expanding_trend_stretch(y, min_history=24)

    for i in (30, 100, 239):
        t = np.arange(i + 1, dtype=float)
        b, a = np.polyfit(t, y[: i + 1], 1)
        resid = y[: i + 1] - (a + b * t)
        sigma = np.sqrt((resid**2).sum() / (i + 1 - 2))
        assert log_gap[i] == pytest.approx(resid[-1], rel=1e-9, abs=1e-12)
        assert sigma_gap[i] == pytest.approx(resid[-1] / sigma, rel=1e-9)
        assert slope[i] == pytest.approx(b, rel=1e-9)


def test_expanding_trend_uses_no_future_information():
    """Truncating the series must not change any value before the cut."""
    rng = np.random.default_rng(11)
    y = np.cumsum(rng.normal(0.003, 0.012, 200)) + 12.0
    full, _, _ = t03.expanding_trend_stretch(y, min_history=24)
    cut, _, _ = t03.expanding_trend_stretch(y[:150], min_history=24)
    np.testing.assert_allclose(full[:150], cut, rtol=1e-10, equal_nan=True)


def test_expanding_trend_masks_short_history():
    y = np.linspace(12.0, 13.0, 100)
    log_gap, _, _ = t03.expanding_trend_stretch(y, min_history=60)
    assert np.isnan(log_gap[:59]).all()
    assert not np.isnan(log_gap[59:]).any()


def test_slope_recovers_a_planted_coefficient():
    rng = np.random.default_rng(3)
    x = rng.normal(size=5000)
    y = 0.37 * x + rng.normal(scale=0.1, size=5000)
    assert t03._slope(x, y) == pytest.approx(0.37, abs=0.01)


def test_block_bootstrap_is_wider_than_naive_when_blocks_are_correlated():
    """Rows inside a block share a shock, so block resampling must widen the CI."""
    rng = np.random.default_rng(5)
    n_blocks, per_block = 40, 50
    dates = np.repeat(np.arange(n_blocks), per_block)
    shock = np.repeat(rng.normal(scale=1.0, size=n_blocks), per_block)
    x = rng.normal(size=n_blocks * per_block) + shock
    y = 0.2 * x + shock + rng.normal(scale=0.2, size=n_blocks * per_block)

    boot = t03._block_bootstrap(x, y, dates, n_boot=300, seed=1)
    xc = x - x.mean()
    resid = y - y.mean() - t03._slope(x, y) * xc
    naive_se = np.sqrt((resid @ resid) / (len(x) - 2) / (xc @ xc))
    assert boot["se"] > naive_se
    assert boot["n_months"] == n_blocks


def test_block_bootstrap_is_deterministic_given_a_seed():
    rng = np.random.default_rng(2)
    dates = np.repeat(np.arange(20), 10)
    x = rng.normal(size=200)
    y = 0.5 * x + rng.normal(size=200)
    a = t03._block_bootstrap(x, y, dates, n_boot=100, seed=99)
    b = t03._block_bootstrap(x, y, dates, n_boot=100, seed=99)
    assert a["se"] == b["se"] and a["ci"] == b["ci"]


def test_track_modules_delegate_to_the_shared_numeric_core():
    """Tracks must not carry private copies of the estimator any more."""
    import vintagerisk.tracks.t03_stretch_reversion as _t03
    import vintagerisk.tracks.t04_t05_supply as _t45

    assert not hasattr(_t45, "_two_way_demean")
    assert not hasattr(_t45, "_metro_block_bootstrap")
    assert _t03._slope(np.array([0.0, 1.0, 2.0]), np.array([1.0, 3.0, 5.0])) == pytest.approx(2.0)


def test_two_way_demeaning_removes_both_fixed_effects():
    rng = np.random.default_rng(13)
    units = np.repeat(np.arange(30), 10)
    years = np.tile(np.arange(10), 30)
    value = 5.0 + units * 0.3 + years * 0.7 + rng.normal(scale=0.1, size=300)
    frame = pd.DataFrame({"region_id": units, "year": years, "value": value})
    from vintagerisk import panelmath as pm

    absorbed = pm.demean_two_way(
        frame["value"].to_numpy(),
        pm.group_codes(frame["region_id"].to_numpy())[0],
        pm.group_codes(frame["year"].to_numpy())[0],
    )
    out = frame.assign(value=absorbed.values[:, 0])
    assert out.groupby("region_id")["value"].mean().abs().max() < 1e-8
    assert out.groupby("year")["value"].mean().abs().max() < 1e-8


def test_two_way_demeaning_recovers_a_planted_within_slope():
    """Fixed effects must absorb the nuisance, not the signal."""
    rng = np.random.default_rng(17)
    units = np.repeat(np.arange(40), 12)
    years = np.tile(np.arange(12), 40)
    x = rng.normal(size=480)
    y = 2.0 * x + units * 0.5 + years * 1.3 + rng.normal(scale=0.05, size=480)
    from vintagerisk import panelmath as pm

    absorbed = pm.demean_two_way(np.column_stack([x, y]), units, years)
    beta = pm.ols(absorbed.values[:, :1], absorbed.values[:, 1])[0]
    assert beta == pytest.approx(2.0, abs=0.02)


def test_cohort_excludes_metros_not_observed_in_the_purchase_month():
    """A metro whose record starts after the cohort date is not in the cohort.

    The loop used to take each metro's first month on or after ``start``, so a
    record beginning in 2011 entered the 2006 cohort as a 2011 purchase.
    """
    from vintagerisk.tracks import t02_rent_vs_buy as t02

    dates = pd.date_range("2006-01-31", periods=180, freq="ME")
    rows = []
    for metro, offset in (("Early, XX", 0), ("Late, XX", 60)):
        for d in dates[offset:]:
            rows.append(
                {"metro": metro, "size_rank": 1, "date": d, "median_price": 2e5, "median_rent": 1e3}
            )
    frame = pd.DataFrame(rows)
    out = t02.simulate_cohort(
        frame,
        pd.Timestamp("2006-06-30"),
        assume=t02.BuyRentAssumptions(),
        mortgage_rate=0.06,
        min_months=120,
        max_months=120,
    )
    assert list(out["metro"]) == ["Early, XX"]

    empty = t02.simulate_cohort(
        frame[frame["metro"] == "Late, XX"],
        pd.Timestamp("2006-06-30"),
        assume=t02.BuyRentAssumptions(),
        mortgage_rate=0.06,
        min_months=120,
    )
    assert empty.empty and "price_to_rent_at_purchase" in empty.columns


def test_anchored_rent_history_keeps_growth_and_meets_the_anchor(monkeypatch):
    """The shared splice keeps the supplied shape's growth and lands on ZORI."""
    from vintagerisk import ingest

    months = pd.date_range("2006-01-31", "2016-12-31", freq="ME")
    panel = pd.DataFrame(
        {
            "region_id": 1,
            "metro": "Somewhere, XX",
            "state": "XX",
            "size_rank": 1,
            "date": months,
            "median_rent": np.where(months >= pd.Timestamp("2015-01-31"), 1500.0, np.nan),
        }
    )
    monkeypatch.setattr(ingest, "regular_panel", lambda: panel)
    monkeypatch.setattr(
        ingest, "crosswalk", lambda: pd.DataFrame({"region_id": [1], "cbsa": [99999]})
    )
    annual = pd.DataFrame(
        {"cbsa": 99999, "year": range(2006, 2016), "shape": 800.0 * 1.03 ** np.arange(10)}
    )
    out = ingest.anchored_rent_history(annual, "test_shape")
    pre = out[out["rent_source"] == "test_shape"].set_index("date")["rent"]
    # Level ignored, growth kept: June-to-June growth equals the shape's 3%.
    assert pre.loc["2010-06-30"] / pre.loc["2009-06-30"] == pytest.approx(1.03, rel=1e-9)
    # The month before the splice sits one month of 3%/yr growth below ZORI.
    assert pre.iloc[-1] < 1500.0 and pre.iloc[-1] > 1500.0 / 1.03


def test_permit_text_parser_closes_its_file(tmp_path):
    """The Census permit parser once iterated over a bare open() and left one
    file handle per year to the garbage collector (a ResourceWarning per
    file). Parse a two-row sample and require no ResourceWarning."""
    import gc
    import warnings

    from vintagerisk import ingest

    sample = tmp_path / "permits_sample.txt"
    sample.write_text(
        "CSA CBSA  Name                                   Total 1 Unit 2 Units   Units  or more  or more\n"
        "\n"
        "999 10180 Abilene, TX                             306     292      14       0       0       0\n"
        "184 10420 Akron, OH                             1,690     666       0       8      16       1\n",
        encoding="latin-1",
    )
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always", ResourceWarning)
        df = ingest._permits_txt(sample)
        gc.collect()
    assert not [w for w in caught if issubclass(w.category, ResourceWarning)]
    assert df["cbsa"].tolist() == [10180, 10420]
    assert df["total"].tolist() == [306, 1690]
    assert df["name"].tolist() == ["Abilene, TX", "Akron, OH"]
