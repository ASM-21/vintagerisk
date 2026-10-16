"""Tests for the numeric core.

These are the tests that matter most in this repo: every headline coefficient
flows through these functions, and a fast implementation that is subtly different
from the slow one it replaced would corrupt everything downstream while looking
perfectly healthy. So each primitive is checked against either a naive
implementation or a planted answer, never against itself.
"""

import numpy as np
import pandas as pd
import pytest

from vintagerisk import panelmath as pm


def test_group_codes_are_dense_and_stable():
    codes, n = pm.group_codes(np.array(["b", "a", "b", "c", "a"]))
    assert n == 3
    assert sorted(set(codes.tolist())) == [0, 1, 2]
    # Same label always maps to the same code.
    assert codes[0] == codes[2] and codes[1] == codes[4]


def test_group_codes_handles_datetimes():
    dates = pd.to_datetime(["2020-01-31", "2020-02-29", "2020-01-31"]).to_numpy()
    codes, n = pm.group_codes(dates)
    assert n == 2 and codes[0] == codes[2]


def test_demean_two_way_matches_naive_alternating_projection():
    rng = np.random.default_rng(4)
    units = np.repeat(np.arange(25), 8)
    times = np.tile(np.arange(8), 25)
    y = 3.0 + units * 0.4 + times * 1.1 + rng.normal(scale=0.3, size=200)

    frame = pd.DataFrame({"u": units, "t": times, "y": y})
    naive = frame.copy()
    for _ in range(60):
        naive["y"] -= naive.groupby("u")["y"].transform("mean")
        naive["y"] -= naive.groupby("t")["y"].transform("mean")

    fast = pm.demean_two_way(y, units, times)
    np.testing.assert_allclose(fast.values[:, 0], naive["y"].to_numpy(), atol=1e-9)


def test_demean_two_way_removes_both_effects_to_tolerance():
    rng = np.random.default_rng(6)
    units = np.repeat(np.arange(30), 10)
    times = np.tile(np.arange(10), 30)
    y = units * 2.0 + times * 5.0 + rng.normal(size=300)
    result = pm.demean_two_way(y, units, times, tol=1e-12)
    frame = pd.DataFrame({"u": units, "t": times, "y": result.values[:, 0]})
    assert abs(frame.groupby("u")["y"].mean()).max() < 1e-11
    assert abs(frame.groupby("t")["y"].mean()).max() < 1e-11
    assert result.converged


def test_demean_two_way_recovers_a_planted_within_slope():
    rng = np.random.default_rng(9)
    units = np.repeat(np.arange(40), 12)
    times = np.tile(np.arange(12), 40)
    x = rng.normal(size=480)
    y = 2.0 * x + units * 0.5 + times * 1.3 + rng.normal(scale=0.05, size=480)
    absorbed = pm.demean_two_way(np.column_stack([x, y]), units, times)
    beta = pm.ols(absorbed.values[:, :1], absorbed.values[:, 1])[0]
    assert beta == pytest.approx(2.0, abs=0.02)


def test_demean_two_way_raises_rather_than_returning_unabsorbed_data():
    """Under-iteration must fail loudly, not return half-absorbed data.

    This is the whole reason the fixed twelve-iteration loop was replaced: a
    partially absorbed frame estimates the wrong thing and looks completely
    normal doing it.
    """
    rng = np.random.default_rng(21)
    units = np.repeat(np.arange(20), 9)
    times = np.tile(np.arange(9), 20)
    y = units * 3.0 + times * 7.0 + rng.normal(size=180)

    with pytest.raises(pm.ConvergenceError, match="did not converge"):
        pm.demean_two_way(y, units, times, max_iter=1, tol=1e-14)

    loose = pm.demean_two_way(y, units, times, max_iter=1, tol=1e-14, strict=False)
    assert loose.converged is False
    assert loose.max_group_mean > 1e-14
    # And with enough iterations the same data converges fine.
    assert pm.demean_two_way(y, units, times, tol=1e-14).converged


def test_demean_two_way_converges_slowly_on_a_weakly_connected_panel():
    """Two clusters joined by a single observation: the case that motivates a
    convergence check rather than a fixed iteration count."""
    rows = []
    for unit in range(6):
        cluster = 0 if unit < 3 else 1
        for step in range(4):
            rows.append((unit, cluster * 4 + step))
    rows.append((0, 4))  # the single bridge between the two clusters
    units = np.array([r[0] for r in rows])
    times = np.array([r[1] for r in rows])
    rng = np.random.default_rng(31)
    y = units * 2.0 + times * 1.5 + rng.normal(size=len(rows))

    fast = pm.demean_two_way(y, units, times, tol=1e-10)
    assert fast.converged
    # It needs materially more than the one pass a well-connected panel wants.
    assert fast.n_iter > 3


def test_simple_slope_matches_ols_and_polyfit():
    rng = np.random.default_rng(2)
    x = rng.normal(size=500)
    y = 1.7 * x + rng.normal(scale=0.4, size=500)
    assert pm.simple_slope(x, y) == pytest.approx(np.polyfit(x, y, 1)[0], rel=1e-10)


def test_simple_slope_is_nan_on_constant_x():
    assert np.isnan(pm.simple_slope(np.ones(10), np.arange(10.0)))


def test_block_index_partitions_every_row_exactly_once():
    labels = np.array(["a", "b", "a", "c", "b", "a"])
    blocks = pm.block_index(labels)
    assert len(blocks) == 3
    assert sorted(np.concatenate(blocks).tolist()) == list(range(6))
    for block in blocks:
        assert len({labels[i] for i in block}) == 1


def test_block_bootstrap_widens_versus_naive_when_blocks_are_correlated():
    rng = np.random.default_rng(5)
    n_blocks, per_block = 40, 50
    labels = np.repeat(np.arange(n_blocks), per_block)
    shock = np.repeat(rng.normal(size=n_blocks), per_block)
    x = rng.normal(size=n_blocks * per_block) + shock
    y = 0.2 * x + shock + rng.normal(scale=0.2, size=n_blocks * per_block)

    result = pm.block_bootstrap(x, y, labels, n_boot=400, seed=1)
    xc = x - x.mean()
    resid = y - y.mean() - pm.simple_slope(x, y) * xc
    naive_se = np.sqrt((resid @ resid) / (len(x) - 2) / (xc @ xc))
    assert result.se[0] > naive_se
    assert result.n_blocks == n_blocks


def test_block_bootstrap_is_deterministic_given_a_seed():
    rng = np.random.default_rng(3)
    labels = np.repeat(np.arange(20), 10)
    x = rng.normal(size=200)
    y = 0.5 * x + rng.normal(size=200)
    a = pm.block_bootstrap(x, y, labels, n_boot=100, seed=7)
    b = pm.block_bootstrap(x, y, labels, n_boot=100, seed=7)
    assert a.se[0] == b.se[0] and a.ci_low[0] == b.ci_low[0]


def test_block_bootstrap_treats_a_twice_drawn_block_as_two_units():
    """If duplicate draws were merged into one unit, the interval would shrink.

    Constructed so each block has a large unit effect: merging duplicates would
    absorb across them and visibly change the spread.
    """
    rng = np.random.default_rng(11)
    n_blocks, per_block = 12, 6
    labels = np.repeat(np.arange(n_blocks), per_block)
    times = np.tile(np.arange(per_block), n_blocks)
    unit_effect = np.repeat(rng.normal(scale=10.0, size=n_blocks), per_block)
    x = rng.normal(size=n_blocks * per_block)
    y = 0.8 * x + unit_effect + rng.normal(scale=0.1, size=n_blocks * per_block)

    result = pm.block_bootstrap(
        x, y, labels, unit_labels=labels, time_labels=times, n_boot=200, seed=2
    )
    # The point estimate must still recover the planted within slope.
    assert result.point[0] == pytest.approx(0.8, abs=0.05)
    assert result.ci_low[0] < 0.8 < result.ci_high[0]


def test_compound_with_flows_matches_the_explicit_loop():
    rng = np.random.default_rng(1)
    flows = rng.normal(500, 200, 360)
    value, expected = 1000.0, []
    for flow in flows:
        value = value * 1.006 + flow
        expected.append(value)
    fast = pm.compound_with_flows(1000.0, 0.006, flows)
    np.testing.assert_allclose(fast, expected, rtol=1e-12)


def test_compound_with_flows_handles_zero_rate_and_negative_flows():
    flows = np.array([-100.0, -100.0, 50.0])
    out = pm.compound_with_flows(500.0, 0.0, flows)
    np.testing.assert_allclose(out, [400.0, 300.0, 350.0])


def test_block_bootstrap_detects_whether_blocks_nest_in_units():
    """The nesting rule decides which effects a draw absorbs, so pin it."""
    # Blocks == units: each block sits in exactly one unit.
    blocks = np.array([0, 0, 1, 1, 2, 2])
    assert pm._blocks_nest_in_units(blocks, blocks)
    # A single global unit: blocks still nest (trivially, all in unit 0).
    assert pm._blocks_nest_in_units(blocks, np.zeros(6, dtype=int))
    # Blocks straddling units: not nested.
    straddle = np.array([0, 1, 0, 1, 0, 1])
    assert not pm._blocks_nest_in_units(blocks, straddle)


def test_block_bootstrap_point_estimate_lies_inside_its_own_interval():
    """The symptom that exposed the block/unit confusion.

    Blocks are months and the only fixed effect is time, so no per-block unit
    should be minted. If one were, the draws would absorb a different model from
    the point estimate and the interval would drift off it.
    """
    rng = np.random.default_rng(23)
    n_months, per_month = 30, 25
    months = np.repeat(np.arange(n_months), per_month)
    years = months // 6
    x = rng.normal(size=n_months * per_month)
    y = -0.4 * x + years * 0.3 + rng.normal(scale=0.3, size=n_months * per_month)

    result = pm.block_bootstrap(
        x,
        y,
        months,
        unit_labels=np.zeros(len(y), dtype=int),
        time_labels=years,
        n_boot=400,
        seed=4,
    )
    assert result.ci_low[0] <= result.point[0] <= result.ci_high[0]
    assert result.point[0] == pytest.approx(-0.4, abs=0.05)
