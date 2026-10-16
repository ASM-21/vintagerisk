"""Every documented parameter must actually change what it claims to control.

Four bugs in this repo were levers that appeared connected and were not, and each
looked exactly like a robust result: "changing this setting does not move the
answer" is reassuring text for a disconnected wire. Two were found by writing
this module.
"""

import pytest
from conftest import needs_data

from vintagerisk import levers


def test_no_parameter_is_silently_disconnected():
    """Runs without the data cache, so a broken lever fails fast."""
    broken = [r.name for r in levers.audit(include_data=False) if not r.ok]
    assert not broken, f"disconnected parameters: {broken}"


def test_every_assumption_field_is_probed():
    """A new field with no probe would be untested by construction."""
    import dataclasses

    from vintagerisk.tracks.t02_rent_vs_buy import BuyRentAssumptions

    fields = {f.name for f in dataclasses.fields(BuyRentAssumptions)}
    assert fields == set(levers.ASSUMPTION_PROBES), (
        "BuyRentAssumptions fields and lever probes have diverged"
    )


def test_removed_dead_flag_stays_removed():
    """`rent_growth_from_data` was declared, never read, and implied an
    alternative behaviour that did not exist."""
    import dataclasses

    from vintagerisk.tracks.t02_rent_vs_buy import BuyRentAssumptions

    names = {f.name for f in dataclasses.fields(BuyRentAssumptions)}
    assert "rent_growth_from_data" not in names


def test_no_stale_inertness_exemptions():
    """An exemption claiming a live parameter is inert would hide a regression."""
    assert levers.stale_inert_entries() == []


@needs_data
def test_track6_unlevered_return_honours_the_shared_assumptions():
    """The latent bug: carry was a constant maintained in parallel, so the
    levered return responded to overrides and the unlevered one did not."""
    from dataclasses import replace

    from vintagerisk.tracks import t06_owner_returns as t06
    from vintagerisk.tracks.t02_rent_vs_buy import BuyRentAssumptions

    base = BuyRentAssumptions()
    low = t06.metro_returns(assume=base)["unlevered_cagr"].median()
    high = t06.metro_returns(assume=replace(base, maintenance=0.03))["unlevered_cagr"].median()
    assert high < low - 0.005


@needs_data
def test_full_audit_including_data_dependent_levers():
    broken = [r.name for r in levers.audit(include_data=True) if not r.ok]
    assert not broken, f"disconnected parameters: {broken}"


def test_probe_detects_a_deliberately_disconnected_parameter():
    """The audit must be able to fail, not merely pass."""
    result = levers._probe("fake", "ignored", lambda value: 42.0, 1, 2)
    assert result.moved is False
    assert result.ok is False
    assert "INERT" in result.line()


def test_probe_detects_a_connected_parameter():
    result = levers._probe("fake", "used", lambda value: float(value), 1, 2)
    assert result.moved is True and result.ok is True


def test_report_is_readable_without_data():
    text = levers.report(include_data=False)
    assert "lever audit" in text
    assert "disconnected" in text


@pytest.mark.parametrize("field", ["down_payment", "maintenance", "invest_return"])
def test_key_assumptions_move_the_simulation_materially(field):
    """Not just non-zero: a lever that moves the answer by a rounding error is
    effectively disconnected too."""
    from dataclasses import replace

    from vintagerisk.tracks.t02_rent_vs_buy import BuyRentAssumptions

    base = BuyRentAssumptions()
    default, alternative = levers.ASSUMPTION_PROBES[field]
    baseline = levers._simulate_advantage(replace(base, **{field: default}))
    moved = levers._simulate_advantage(replace(base, **{field: alternative}))
    assert abs(moved - baseline) > 1000.0
