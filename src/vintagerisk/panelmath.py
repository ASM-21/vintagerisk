"""Numeric primitives for panel estimation: fixed effects, OLS, block bootstrap.

Extracted from the tracks because three of them were carrying near-duplicate
implementations, and because the original versions had two problems worth fixing
properly rather than patching in place.

**The fixed-effect absorption did not check convergence.** It ran alternating
projections a fixed twelve times. On this panel twelve happens to be enough
(residual group means reach 1e-15), but "happens to be enough" is not a property
you want load-bearing: alternating projections converge at a rate set by how well
connected the panel's unit-time graph is, so a sparser panel, an unbalanced
subsample, or a bootstrap draw that happens to isolate a cluster can converge far
more slowly. :func:`demean_two_way` iterates to a tolerance and raises if it
cannot reach one, so a silent failure becomes a loud one.

**The block bootstrap rebuilt pandas objects inside the resampling loop.** Each
draw concatenated hundreds of small frames and ran twenty-four groupby-transform
passes. Working on integer code arrays and ``np.bincount`` instead makes the same
computation roughly two orders of magnitude cheaper, which is what makes it
affordable to raise the draw count rather than lower it.

Everything here is plain numpy and is tested against the naive implementations it
replaces, because a fast estimator that is subtly different from the slow one is
worse than no estimator at all.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

DEFAULT_TOL = 1e-10
DEFAULT_MAX_ITER = 200


class ConvergenceError(RuntimeError):
    """Raised when alternating projections fail to absorb the fixed effects."""


def group_codes(values: np.ndarray) -> tuple[np.ndarray, int]:
    """Map arbitrary labels to dense integer codes ``0..k-1``.

    ``np.unique`` with ``return_inverse`` handles strings, ints, and datetimes
    alike, which matters because blocks in this repo are variously metro names,
    region ids, and month timestamps.
    """
    _, codes = np.unique(values, return_inverse=True)
    codes = np.asarray(codes, dtype=np.intp).ravel()
    return codes, int(codes.max()) + 1 if codes.size else 0


def _group_means(x: np.ndarray, codes: np.ndarray, n_groups: int, counts: np.ndarray) -> np.ndarray:
    return np.bincount(codes, weights=x, minlength=n_groups) / counts


@dataclass(frozen=True)
class DemeanResult:
    """Absorbed data plus evidence that the absorption actually worked."""

    values: np.ndarray
    n_iter: int
    max_group_mean: float
    converged: bool


def demean_two_way(
    values: np.ndarray,
    unit_codes: np.ndarray,
    time_codes: np.ndarray,
    *,
    tol: float = DEFAULT_TOL,
    max_iter: int = DEFAULT_MAX_ITER,
    strict: bool = True,
) -> DemeanResult:
    """Absorb unit and time fixed effects from every column of ``values``.

    ``values`` is ``(n_obs, n_cols)``; each column is demeaned jointly so the
    resulting slope is the within estimator. Iterates until the largest absolute
    group mean falls below ``tol``.

    With ``strict``, failure to converge raises rather than returning a partially
    absorbed frame that would look fine and estimate the wrong thing.
    """
    values = np.array(values, dtype=float, copy=True)
    if values.ndim == 1:
        values = values[:, None]
    n_units = int(unit_codes.max()) + 1 if unit_codes.size else 0
    n_times = int(time_codes.max()) + 1 if time_codes.size else 0
    unit_counts = np.bincount(unit_codes, minlength=n_units).astype(float)
    time_counts = np.bincount(time_codes, minlength=n_times).astype(float)
    unit_counts[unit_counts == 0] = 1.0
    time_counts[time_counts == 0] = 1.0

    worst = np.inf
    used = 0
    while used < max_iter:
        used += 1
        worst = 0.0
        for j in range(values.shape[1]):
            column = values[:, j]
            means = _group_means(column, unit_codes, n_units, unit_counts)
            column -= means[unit_codes]
            means = _group_means(column, time_codes, n_times, time_counts)
            column -= means[time_codes]
            worst = max(
                worst,
                float(np.abs(_group_means(column, unit_codes, n_units, unit_counts)).max()),
                float(np.abs(_group_means(column, time_codes, n_times, time_counts)).max()),
            )
        if worst < tol:
            break
    converged = worst < tol
    if strict and not converged:
        raise ConvergenceError(
            f"two-way demeaning did not converge in {max_iter} iterations "
            f"(max |group mean| = {worst:.3e}, tol = {tol:.1e}). The panel's "
            "unit-time graph may be poorly connected."
        )
    return DemeanResult(values, used, worst, converged)


def ols(x: np.ndarray, y: np.ndarray) -> np.ndarray:
    """Least squares coefficients with no intercept (assumed already absorbed)."""
    x = np.asarray(x, dtype=float)
    if x.ndim == 1:
        x = x[:, None]
    return np.linalg.lstsq(x, np.asarray(y, dtype=float), rcond=None)[0]


def simple_slope(x: np.ndarray, y: np.ndarray) -> float:
    """Univariate slope with an intercept, the covariance form.

    Kept separate from :func:`ols` because it is the hot path in track 3's
    bootstrap and avoiding lstsq there is worth a large constant factor.
    """
    x = np.asarray(x, dtype=float)
    y = np.asarray(y, dtype=float)
    xc = x - x.mean()
    denom = float(xc @ xc)
    return float(xc @ (y - y.mean()) / denom) if denom > 0 else np.nan


def block_index(block_labels: np.ndarray) -> list[np.ndarray]:
    """Row indices for each block, in stable label order.

    Precomputed once so a bootstrap draw is a concatenate rather than a scan.
    """
    codes, n_blocks = group_codes(block_labels)
    order = np.argsort(codes, kind="stable")
    boundaries = np.searchsorted(codes[order], np.arange(n_blocks + 1))
    return [order[boundaries[i] : boundaries[i + 1]] for i in range(n_blocks)]


@dataclass(frozen=True)
class BootstrapResult:
    point: np.ndarray
    se: np.ndarray
    ci_low: np.ndarray
    ci_high: np.ndarray
    n_draws: int
    n_blocks: int

    def as_dict(self, names) -> dict:
        names = list(names)
        return {
            "beta": dict(zip(names, self.point.tolist(), strict=True)),
            "block_bootstrap_se": dict(zip(names, self.se.tolist(), strict=True)),
            "ci_low": dict(zip(names, self.ci_low.tolist(), strict=True)),
            "ci_high": dict(zip(names, self.ci_high.tolist(), strict=True)),
            "n_bootstrap_draws": self.n_draws,
            "n_blocks": self.n_blocks,
        }


def _blocks_nest_in_units(block_codes: np.ndarray, unit_codes: np.ndarray) -> bool:
    """True when each block sits entirely inside one unit.

    This decides how unit identity is rebuilt in a resample, and getting it wrong
    is not a stylistic matter: it silently changes which effects get absorbed.
    """
    order = np.argsort(block_codes, kind="stable")
    b, u = block_codes[order], unit_codes[order]
    starts = np.flatnonzero(np.r_[True, b[1:] != b[:-1]])
    ends = np.r_[starts[1:], len(b)]
    return all(len(np.unique(u[i:j])) == 1 for i, j in zip(starts, ends, strict=True))


def block_bootstrap(
    x: np.ndarray,
    y: np.ndarray,
    block_labels: np.ndarray,
    *,
    unit_labels: np.ndarray | None = None,
    time_labels: np.ndarray | None = None,
    n_boot: int = 400,
    seed: int = 0,
    tol: float = DEFAULT_TOL,
) -> BootstrapResult:
    """Resample whole blocks with replacement and refit.

    When ``unit_labels`` and ``time_labels`` are supplied the fixed effects are
    re-absorbed inside every draw, which is the correct thing to do: absorbing
    once and then resampling would treat the estimated effects as known and
    understate the spread.

    HOW UNIT IDENTITY IS REBUILT, and why it is not a detail. If blocks nest
    inside units (the usual case here: metro blocks, metro units), then a block
    drawn twice is two independent units, and reusing the original label would
    merge the duplicates and shrink the interval. If blocks do NOT nest inside
    units (month blocks with a single global unit, say), then drawing the same
    month twice creates no new unit, and minting one would absorb a per-draw
    effect nobody asked for. An earlier version always minted new units, which
    made the month-blocked calls absorb month effects instead of the requested
    year effects; the symptom was a point estimate falling outside its own
    interval. The nesting is now detected and handled rather than assumed.
    """
    x = np.asarray(x, dtype=float)
    if x.ndim == 1:
        x = x[:, None]
    y = np.asarray(y, dtype=float)
    blocks = block_index(block_labels)
    n_blocks = len(blocks)
    sizes = np.array([len(b) for b in blocks])

    absorb = unit_labels is not None and time_labels is not None
    if absorb:
        unit_codes = group_codes(np.asarray(unit_labels))[0]
        block_codes = group_codes(np.asarray(block_labels))[0]
        nested = _blocks_nest_in_units(block_codes, unit_codes)
        stacked = np.column_stack([x, y])
        base = demean_two_way(
            stacked, unit_codes, group_codes(time_labels)[0], tol=tol
        ).values
        point = ols(base[:, :-1], base[:, -1])
    else:
        point = ols(x, y) if x.shape[1] > 1 else np.array([simple_slope(x[:, 0], y)])

    rng = np.random.default_rng(seed)
    draws = np.empty((n_boot, x.shape[1]))
    keep = 0
    for _ in range(n_boot):
        picked = rng.integers(0, n_blocks, size=n_blocks)
        idx = np.concatenate([blocks[p] for p in picked])
        xs, ys = x[idx], y[idx]
        if absorb:
            if nested:
                # Each pick is its own unit, even when a block is drawn twice.
                resampled_units = np.repeat(np.arange(n_blocks), sizes[picked])
            else:
                resampled_units = unit_codes[idx]
            resampled_times = group_codes(np.asarray(time_labels)[idx])[0]
            stacked = np.column_stack([xs, ys])
            result = demean_two_way(
                stacked, resampled_units, resampled_times, tol=tol, strict=False
            )
            if not result.converged:
                continue
            xs, ys = result.values[:, :-1], result.values[:, -1]
            beta = ols(xs, ys)
        else:
            beta = ols(xs, ys) if xs.shape[1] > 1 else np.array([simple_slope(xs[:, 0], ys)])
        if np.all(np.isfinite(beta)):
            draws[keep] = beta
            keep += 1
    draws = draws[:keep]

    return BootstrapResult(
        point=np.asarray(point, dtype=float),
        se=draws.std(axis=0, ddof=1),
        ci_low=np.percentile(draws, 2.5, axis=0),
        ci_high=np.percentile(draws, 97.5, axis=0),
        n_draws=keep,
        n_blocks=n_blocks,
    )


def compound_with_flows(initial: float, rate: float, flows: np.ndarray) -> np.ndarray:
    """Balance path of ``value_i = value_{i-1} * (1 + rate) + flows_i``.

    The obvious Python loop is O(n) with interpreter overhead per month and gets
    called once per metro per cohort. The recurrence has a closed form, so this
    computes the same path with two cumulative operations. Exact to floating
    point against the loop, which :mod:`tests.test_methods` checks.
    """
    flows = np.asarray(flows, dtype=float)
    n = len(flows)
    growth = (1.0 + rate) ** np.arange(1, n + 1)
    return growth * (initial + np.cumsum(flows / growth))
