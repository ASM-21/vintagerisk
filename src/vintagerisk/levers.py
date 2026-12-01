"""Does every parameter in this codebase actually do anything?

Three separate bugs here were levers that appeared connected and were not: a
crosswalk keyed on a stale metro name, a default argument bound at import so a
module global could never override it, and a regex whose empty match silently
deleted three sections of a document. Each reported success. A fourth was found
by writing this module: :class:`BuyRentAssumptions` carried a
``rent_growth_from_data`` flag that nothing ever read, and track 6 computed its
unlevered return from a hardcoded carrying cost maintained in parallel with the
assumptions it was supposed to share, so overriding maintenance moved the levered
return and left the unlevered one untouched.

The common shape is that a disconnected lever is indistinguishable from a robust
result. "Changing this setting does not move the answer" reads as reassuring and
is, quite often, a bug.

So each documented parameter is perturbed and the output is checked to move. A
parameter that does not move it must be listed in :data:`EXPECTED_INERT` with a
reason, which forces the distinction to be made deliberately rather than
discovered later. The audit fails on anything inert that is not on that list.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, replace
from typing import Any

import numpy as np

from .tracks import t02_rent_vs_buy as t02
from .tracks import t06_owner_returns as t06
from .tracks import t09_affordability as t09

#: Parameters that legitimately do not move a given output, with the reason.
#: Anything inert and absent from this list is treated as a broken lever.
EXPECTED_INERT: dict[str, str] = {}


@dataclass
class LeverResult:
    name: str
    parameter: str
    baseline: float
    perturbed: float
    moved: bool
    expected_inert: bool
    reason: str = ""

    @property
    def ok(self) -> bool:
        """Connected, or documented as inert and genuinely inert."""
        return self.moved or self.expected_inert

    def line(self) -> str:
        if self.moved:
            delta = abs(self.perturbed - self.baseline)
            return f"[ok]   {self.name:<44} moves output by {delta:.6g}"
        if self.expected_inert:
            return f"[note] {self.name:<44} inert, documented"
        return f"[FAIL] {self.name:<44} INERT: the parameter is not connected"


def _probe(
    name: str,
    parameter: str,
    run: Callable[[Any], float],
    baseline_value: Any,
    perturbed_value: Any,
    tol: float = 1e-9,
) -> LeverResult:
    baseline = float(run(baseline_value))
    perturbed = float(run(perturbed_value))
    moved = bool(np.isfinite(baseline) and np.isfinite(perturbed)) and (
        abs(perturbed - baseline) > tol
    )
    key = f"{name}:{parameter}"
    return LeverResult(
        name=key,
        parameter=parameter,
        baseline=baseline,
        perturbed=perturbed,
        moved=moved,
        expected_inert=key in EXPECTED_INERT,
        reason=EXPECTED_INERT.get(key, ""),
    )


def _simulate_advantage(assume: t02.BuyRentAssumptions) -> float:
    """Owner-minus-renter after ten years on a synthetic but realistic path.

    Synthetic input keeps this fast and independent of the data cache, so the
    audit can run before anything is downloaded.
    """
    months = 120
    prices = 300_000.0 * (1.03 ** (np.arange(months) / 12.0))
    rents = 1_600.0 * (1.025 ** (np.arange(months) / 12.0))
    sim = t02.simulate(prices, rents, 0.055, assume)
    return float(sim["advantage"].iloc[-1])


def _renter_portfolio(assume: t02.BuyRentAssumptions) -> float:
    months = 120
    prices = 300_000.0 * (1.03 ** (np.arange(months) / 12.0))
    rents = 1_600.0 * (1.025 ** (np.arange(months) / 12.0))
    sim = t02.simulate(prices, rents, 0.055, assume)
    return float(sim["renter_portfolio"].iloc[-1])


#: Perturbations for every field of the shared assumptions object.
ASSUMPTION_PROBES = {
    "down_payment": (0.20, 0.05),
    "closing_cost_buy": (0.02, 0.06),
    "closing_cost_sell": (0.06, 0.02),
    "property_tax": (0.011, 0.025),
    "maintenance": (0.01, 0.03),
    "insurance": (0.005, 0.015),
    "invest_return": (0.07, 0.02),
    "interest_deduction_rate": (0.0, 0.30),
    "term_years": (30, 15),
}


def audit_assumptions() -> list[LeverResult]:
    """Every field of :class:`BuyRentAssumptions` must move the simulation."""
    base = t02.BuyRentAssumptions()
    results = []
    for field, (default, alternative) in ASSUMPTION_PROBES.items():
        target = _renter_portfolio if field == "term_years" else _simulate_advantage
        results.append(
            _probe(
                "t02.simulate",
                field,
                lambda value, f=field, fn=target: fn(replace(base, **{f: value})),
                default,
                alternative,
                tol=1e-6,
            )
        )
    return results


def audit_payment_terms() -> list[LeverResult]:
    """Track 9's financing terms must move the required payment."""
    base = t09.PaymentTerms()
    results = []
    for field, (default, alternative) in {
        "down_payment": (0.20, 0.05),
        "term_years": (30, 15),
    }.items():
        results.append(
            _probe(
                "t09.required_payment",
                field,
                lambda value, f=field: float(
                    t09.required_payment(400_000.0, 0.06, replace(base, **{f: value}))
                ),
                default,
                alternative,
                tol=1e-6,
            )
        )
    return results


def audit_cross_track_consistency() -> list[LeverResult]:
    """Track 6's unlevered return must respond to the shared assumptions.

    It once did not: the carrying cost was a module constant maintained in
    parallel with :class:`BuyRentAssumptions`, so overriding maintenance changed
    the levered return and left the unlevered one exactly unchanged. Two numbers
    reported side by side, one honouring the caller and one ignoring it.
    """
    base = t02.BuyRentAssumptions()

    def unlevered(maintenance: float) -> float:
        frame = t06.metro_returns(assume=replace(base, maintenance=maintenance))
        return float(frame["unlevered_cagr"].median())

    return [_probe("t06.metro_returns", "maintenance", unlevered, 0.01, 0.03, tol=1e-6)]


def audit_size_thresholds() -> list[LeverResult]:
    """The metro size cap must change what each track actually estimates.

    Every track takes a ``min_size_rank``, and a cap that silently failed to
    filter would leave results looking stable across a setting that was never
    applied.
    """
    from .tracks import t03_stretch_reversion as t03
    from .tracks import t10_price_to_wage as t10

    return [
        _probe(
            "t03.build_observations",
            "min_size_rank",
            lambda value: float(t03.build_observations(min_size_rank=value)["metro"].nunique()),
            400,
            150,
            tol=0.5,
        ),
        _probe(
            "t10.price_to_wage_panel",
            "min_size_rank",
            lambda value: float(t10.price_to_wage_panel(min_size_rank=value)["metro"].nunique()),
            300,
            120,
            tol=0.5,
        ),
        _probe(
            "t09.wage_panel",
            "min_size_rank",
            lambda value: float(t09.wage_panel(min_size_rank=value)["metro"].nunique()),
            200,
            80,
            tol=0.5,
        ),
    ]


def audit_rent_history() -> list[LeverResult]:
    """Track 8's rent-history argument must change the cohort it simulates.

    Track 12 re-runs track 8 by passing an ACS-shaped history through this
    argument. If it were silently ignored, "the conclusion survives the second
    rent series" would be the reassuring text of a disconnected wire.
    """
    from .tracks import t08_crash_cohorts as t08
    from .tracks import t12_second_series as t12

    series = {"fmr": None, "acs": t12.acs_shaped_rent_series()}
    return [
        _probe(
            "t08.cohort_outcomes",
            "rent_series",
            lambda key: float(
                t08.cohort_outcomes("2009-06-30", rent_series=series[key])[
                    "final_advantage_pct_of_price"
                ].median()
            ),
            "fmr",
            "acs",
            tol=1e-9,
        )
    ]


def stale_inert_entries() -> list[str]:
    """Entries claiming inertness for parameters that actually move.

    A wrong exemption is worse than no exemption: it documents a connection as
    broken and would hide a real regression behind an approved label.
    """
    return [r.name for r in audit(include_data=True) if r.expected_inert and r.moved]


def audit(include_data: bool = True) -> list[LeverResult]:
    results = audit_assumptions() + audit_payment_terms()
    if include_data:
        results += (
            audit_cross_track_consistency() + audit_size_thresholds() + audit_rent_history()
        )
    return results


def report(include_data: bool = True) -> str:
    results = audit(include_data)
    broken = [r for r in results if not r.ok]
    stale = [r.name for r in results if r.expected_inert and r.moved]
    head = f"lever audit: {len(results)} parameters, {len(broken)} disconnected"
    lines = [head, "=" * len(head)]
    lines.extend(r.line() for r in results)
    lines.append("")
    if stale:
        lines.append("Exemptions that are no longer true (remove them):")
        lines.extend(f"  {name}" for name in stale)
        lines.append("")
    if broken:
        lines.append("Disconnected parameters change nothing and must be fixed or removed:")
        lines.extend(f"  {r.name}" for r in broken)
    else:
        lines.append("Every parameter changes the output it claims to control.")
    return "\n".join(lines)


if __name__ == "__main__":  # pragma: no cover
    print(report())
