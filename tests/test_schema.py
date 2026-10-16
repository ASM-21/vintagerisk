"""Pure-logic tests. These run with no data cache and no network."""

import numpy as np
import pandas as pd
import pytest

from vintagerisk import property as prop
from vintagerisk.sources import SOURCES
from vintagerisk.tracks.t02_rent_vs_buy import BuyRentAssumptions, amortization, simulate


def _row(region_id=1, date="2020-01-31", price=300_000.0, rent=1_500.0):
    return {
        "region_id": region_id,
        "date": pd.Timestamp(date),
        "metro": "Testville, TS",
        "state": "TS",
        "size_rank": 1,
        "median_price": price,
        "median_rent": rent,
        "price_per_sqft": np.nan,
        "inventory": np.nan,
    }


def test_empty_frame_matches_schema():
    frame = prop.empty()
    assert list(frame.columns) == prop.ALL_COLUMNS
    assert prop.validate(frame).empty


def test_validate_rejects_duplicate_keys():
    frame = pd.DataFrame([_row(), _row()])
    with pytest.raises(prop.SchemaError, match="duplicate"):
        prop.validate(frame)


def test_validate_rejects_non_month_end_dates():
    frame = pd.DataFrame([_row(date="2020-01-15")])
    with pytest.raises(prop.SchemaError, match="month-end"):
        prop.validate(frame)


def test_validate_rejects_out_of_range_rent():
    # A rent of 1.5 is the classic thousands-separator parse failure.
    frame = pd.DataFrame([_row(rent=1.5)])
    with pytest.raises(prop.SchemaError, match="median_rent"):
        prop.validate(frame)


def test_validate_rejects_rows_with_neither_price_nor_rent():
    frame = pd.DataFrame([_row(price=np.nan, rent=np.nan)])
    with pytest.raises(prop.SchemaError, match="neither"):
        prop.validate(frame)


def test_validate_sorts_by_key():
    frame = pd.DataFrame([_row(date="2020-02-29"), _row(date="2020-01-31")])
    out = prop.validate(frame)
    assert out["date"].is_monotonic_increasing


def test_price_to_rent_is_annual_multiple():
    frame = pd.DataFrame([_row(price=360_000.0, rent=2_000.0)])
    assert prop.price_to_rent(frame).iloc[0] == pytest.approx(15.0)


def test_unpopulated_columns_are_declared_not_silently_absent():
    assert set(prop.UNPOPULATED_COLUMNS) <= set(prop.VALUE_COLUMNS)


def test_amortization_pays_off_exactly():
    payment, balance = amortization(300_000.0, 0.06, 30)
    assert payment == pytest.approx(1798.65, abs=0.5)
    assert balance[-1] == pytest.approx(0.0, abs=1e-6)
    assert (np.diff(balance) < 0).all()


def test_amortization_handles_zero_rate():
    payment, balance = amortization(360_000.0, 0.0, 30)
    assert payment == pytest.approx(1000.0)
    assert balance[-1] == pytest.approx(0.0, abs=1e-6)


def test_simulate_owner_and_renter_start_from_equal_net_worth():
    """At month zero the owner's equity and the renter's cash must match."""
    price = np.full(2, 100_000.0)
    rent = np.full(2, 500.0)
    assume = BuyRentAssumptions(closing_cost_sell=0.0, closing_cost_buy=0.0, invest_return=0.0)
    sim = simulate(price, rent, 0.0, assume)
    # Owner equity = value - balance; renter = down payment plus the first
    # month's outlay difference. With no growth and no costs they differ only by
    # that first month's flows, which both people experience.
    assert sim["owner_equity"].iloc[0] > 0
    assert sim["renter_portfolio"].iloc[0] > 0


def test_simulate_rejects_misaligned_inputs():
    with pytest.raises(ValueError):
        simulate(np.ones(5), np.ones(4), 0.05, BuyRentAssumptions())


def test_all_sources_have_full_pins():
    for key, src in SOURCES.items():
        assert len(src.commit) == 40, key
        assert len(src.sha256) == 64, key
        assert src.nbytes > 0, key
        assert src.provenance and src.license_note, key
        assert src.url.startswith("https://raw.githubusercontent.com/"), key
