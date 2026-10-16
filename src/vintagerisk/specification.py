"""Specification curves: does a finding survive the choices nobody had to make?

Two axes of fragility are already measured here. Regime fragility is whether a
number moves when the calendar window moves; composition fragility is whether it
moves when the metro set moves. Both were found to matter, and both overturned a
headline.

A third axis is the one an author is least able to see: the arbitrary decisions
inside their own pipeline. Track 3 uses a 400-metro size cap, a 120-month minimum
history, year fixed effects, and the raw log trend gap. Every one of those is
defensible and none was forced. A finding that only holds at the settings its
author happened to pick is not a finding about housing.

So each surviving result is re-estimated across the full grid of defensible
alternatives and the whole distribution is reported, not a preferred point. The
question is not "what is the coefficient" but "across every reasonable way to
compute it, how often does the conclusion hold".

WHAT COUNTS AS DEFENSIBLE is itself a judgement, and it is made explicit in the
grids below rather than buried. The grids deliberately include settings that
would weaken the result, because a specification curve chosen to flatter its
finding is worse than no curve at all.
"""

from __future__ import annotations

import itertools
from dataclasses import dataclass

import numpy as np
import pandas as pd

from .tracks import t03_stretch_reversion as t03
from .tracks import t07_falsification as t07
from .tracks import t10_price_to_wage as t10


@dataclass
class Spec:
    """One estimate under one combination of choices."""

    settings: dict
    beta: float
    ci_low: float
    ci_high: float
    n: int

    @property
    def significant(self) -> bool:
        return self.ci_low > 0 or self.ci_high < 0


def _summarise(specs: list[Spec], expected_sign: int) -> dict:
    betas = np.array([s.beta for s in specs])
    same_sign = np.array([np.sign(s.beta) == expected_sign for s in specs])
    signif = np.array([s.significant for s in specs])
    agree = same_sign & signif
    return {
        "n_specifications": len(specs),
        "median_beta": float(np.median(betas)),
        "min_beta": float(betas.min()),
        "max_beta": float(betas.max()),
        "share_same_sign": float(same_sign.mean()),
        "share_significant": float(signif.mean()),
        "share_significant_and_same_sign": float(agree.mean()),
        "share_significant_opposite_sign": float((signif & ~same_sign).mean()),
    }


# ------------------------------------------------------------------ track 3


#: Every choice in track 3 that could defensibly have gone another way.
TRACK3_GRID = {
    "min_size_rank": [200, 400, 900],
    # 180 is dropped: it leaves zero usable observations at a ten-year horizon,
    # since a metro then needs 15 years of data before contributing one row.
    "min_history_months": [60, 90, 120],
    "measure": ["stretch", "stretch_sigma"],
    "balanced_panel": [False, True],
}


def track3_curve(horizon: int = 10, n_boot: int = 300) -> list[Spec]:
    """Re-estimate the ten-year reversion across the grid.

    The ten-year result is the one that survived regime and composition attacks,
    so it is the one most worth trying to break. Note the grid includes
    ``stretch_sigma``, the measure documented elsewhere as contaminated by sample
    age: a specification curve should contain the choices an author rejected, or
    it only reports how consistent they were with themselves.
    """
    balanced = t07.early_entrants()
    specs: list[Spec] = []
    keys = list(TRACK3_GRID)
    for combo in itertools.product(*(TRACK3_GRID[k] for k in keys)):
        settings = dict(zip(keys, combo, strict=True))
        obs = t03.build_observations(
            min_size_rank=settings["min_size_rank"],
            min_history=settings["min_history_months"],
        )

        if settings["balanced_panel"]:
            obs = obs[obs["metro"].isin(balanced)]
        column = f"fwd_{horizon}y"
        if len(obs.dropna(subset=[settings["measure"], column])) < 1000:
            continue
        fit = t03.regress_horizon(
            obs, horizon, measure=settings["measure"], n_boot=n_boot
        )
        specs.append(
            Spec(settings, fit["beta_per_sigma"], fit["beta_ci_low"], fit["beta_ci_high"], fit["n_observations"])
        )
    return specs


# ----------------------------------------------------------------- track 10


TRACK10_GRID = {
    "min_size_rank": [200, 300, 400],
    "expanding_min_history": [4, 6, 10],
    "exclude_pandemic": [False, True],
    "balanced_panel": [False, True],
}


def track10_curve(horizon: int = 5, n_boot: int = 300) -> list[Spec]:
    """Re-estimate price-to-wage reversion across its own grid."""
    balanced = t07.early_entrants()
    specs: list[Spec] = []
    keys = list(TRACK10_GRID)
    for combo in itertools.product(*(TRACK10_GRID[k] for k in keys)):
        settings = dict(zip(keys, combo, strict=True))
        frame = t10.price_to_wage_panel(min_size_rank=settings["min_size_rank"]).copy()
        frame["ptw_exp"] = t10.expanding_deviation(
            frame, "log_ptw", min_history=settings["expanding_min_history"]
        )
        if settings["exclude_pandemic"]:
            frame = frame[frame["year"] <= 2019]
        if settings["balanced_panel"]:
            frame = frame[frame["metro"].isin(balanced)]
        if len(frame.dropna(subset=["ptw_exp", f"fwd_{horizon}y"])) < 400:
            continue
        fit = t10.regress(
            frame, horizon, measure="ptw_exp", metro_fixed_effects=False, n_boot=n_boot
        )
        specs.append(
            Spec(settings, fit["beta_per_log_point"], fit["beta_ci_low"], fit["beta_ci_high"], fit["n_observations"])
        )
    return specs


# ------------------------------------------------------------------ which
# choice matters most


def influence(specs: list[Spec]) -> dict:
    """Which single choice moves the coefficient most.

    Reported because a curve that is merely "wide" is not actionable. If one
    setting explains most of the spread, that setting is the real finding.
    """
    frame = pd.DataFrame([{**s.settings, "beta": s.beta, "n": s.n} for s in specs])
    out = {}
    for column in frame.columns:
        if column in {"beta", "n"}:
            continue
        means = frame.groupby(column)["beta"].mean()
        sizes = frame.groupby(column)["n"].mean()
        spread = float(means.max() - means.min())
        # A setting that moves neither the coefficient nor the sample size is
        # INERT: it is not evidence of robustness, it is evidence the lever was
        # never connected. Two levers in this module turned out to be exactly
        # that, one because a default argument bound a module global at import
        # and one because the horizon already truncated the years being filtered.
        # Only the first was a bug, and the two look identical until n is checked.
        inert = spread < 1e-12 and float(sizes.max() - sizes.min()) < 1e-9
        out[column] = {
            "spread": spread,
            "sample_size_spread": float(sizes.max() - sizes.min()),
            "inert": bool(inert),
            "by_value": {str(k): float(v) for k, v in means.items()},
        }
    ranked = sorted(out.items(), key=lambda kv: -kv[1]["spread"])
    return {
        "by_choice": out,
        "most_influential": ranked[0][0] if ranked else None,
        "inert_choices": [k for k, v in out.items() if v["inert"]],
    }


def conditional_on(specs: list[Spec], key: str, value, expected_sign: int) -> dict:
    """Summarise the curve restricted to one setting.

    Reported alongside the unconditional curve when a single choice dominates the
    spread. Unconditional robustness is the honest headline, but if the failing
    half of a grid is one setting that can be ruled out on independent evidence,
    hiding that is as misleading as hiding the failures.
    """
    subset = [s for s in specs if s.settings.get(key) == value]
    return {"restricted_to": f"{key}={value}", **_summarise(subset, expected_sign)}


def run(n_boot: int = 300) -> dict:
    t3 = track3_curve(n_boot=n_boot)
    t10_specs = track10_curve(n_boot=n_boot)
    return {
        "track3_reversion_10y": {
            **_summarise(t3, expected_sign=-1),
            "conditional_on_justified_measure": conditional_on(t3, "measure", "stretch", -1),
            "influence": influence(t3),
            "specifications": [
                {**s.settings, "beta": s.beta, "ci": [s.ci_low, s.ci_high], "n": s.n}
                for s in t3
            ],
        },
        "track10_reversion_5y": {
            **_summarise(t10_specs, expected_sign=-1),
            "influence": influence(t10_specs),
        },
        "note": (
            "grids include settings the author rejected elsewhere, such as the "
            "sigma-scaled stretch measure, because a curve built only from "
            "choices the author liked measures self-consistency rather than "
            "robustness"
        ),
    }
