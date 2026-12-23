"""Tests that pin the assembled panel. These need the upstream cache."""

import pandas as pd
import pytest
from conftest import needs_data

from vintagerisk import ingest, validate
from vintagerisk import property as prop

pytestmark = needs_data


def test_all_validation_checks_pass():
    failed = [c.name for c in validate.run_checks() if not c.passed]
    assert not failed, f"failing checks: {failed}"


def test_panel_shape_is_pinned():
    cov = prop.coverage(ingest.metro_panel())
    assert cov.n_rows == 217_800
    assert cov.n_metros == 906
    assert (cov.start, cov.end) == (pd.Timestamp("2000-01-31"), pd.Timestamp("2024-10-31"))


def test_rent_series_starts_2015_not_earlier():
    """Track 2's whole scope change rests on this. If it ever moves, revisit it."""
    panel = ingest.metro_panel()
    first_rent = panel.loc[panel["median_rent"].notna(), "date"].min()
    assert first_rent == pd.Timestamp("2015-01-31")


def test_declared_unpopulated_columns_really_are_empty():
    panel = ingest.metro_panel()
    for col in prop.UNPOPULATED_COLUMNS:
        assert panel[col].notna().sum() == 0


def test_gap_structure_is_pinned():
    gaps = ingest.gap_report()
    assert gaps["gap_months"] == 432
    assert gaps["gap_metros"] == 169
    assert gaps["max_run"] == 5
    assert gaps["share_of_rows"] < 0.005


def test_regular_panel_is_contiguous_and_flags_every_fill():
    regular = ingest.regular_panel()
    assert int(regular["price_interpolated"].sum()) == ingest.gap_report()["gap_months"]
    sample = regular[regular["metro"].isin(["Dallas, TX", "Phoenix, AZ", "San Jose, CA"])]
    for _, grp in sample.groupby("region_id"):
        dates = pd.DatetimeIndex(grp["date"].sort_values())
        assert len(dates) == len(pd.date_range(dates[0], dates[-1], freq="ME"))


def test_regular_panel_does_not_extrapolate_past_observed_range():
    raw, regular = ingest.metro_panel(), ingest.regular_panel()
    for col in ("median_price", "median_rent"):
        a = raw.dropna(subset=[col]).groupby("region_id")["date"].agg(["min", "max"])
        b = regular.dropna(subset=[col]).groupby("region_id")["date"].agg(["min", "max"])
        joined = a.merge(b, how="left", left_index=True, right_index=True, suffixes=("_raw", "_reg"))
        assert (joined["min_raw"] == joined["min_reg"]).all()
        assert (joined["max_raw"] == joined["max_reg"]).all()


def test_bust_magnitudes_are_pinned():
    """The 2008 collapse is the single best-known fact about this data."""
    panel = ingest.metro_panel()
    expected = {"Las Vegas, NV": -0.639, "Phoenix, AZ": -0.564, "Miami, FL": -0.521}
    for metro, value in expected.items():
        series = panel[panel["metro"] == metro].set_index("date")["median_price"]
        window = series.loc["2006-01-01":"2012-12-31"].dropna()
        assert float(window.min() / window.max() - 1.0) == pytest.approx(value, abs=0.002)


def test_case_shiller_agreement_is_pinned():
    check = next(c for c in validate.run_checks() if c.name == "case_shiller_yoy_corr_median")
    assert check.value == pytest.approx(0.9468, abs=0.002)
    assert min(check.extra.values()) > 0.80


def test_mortgage_series_window_is_pinned():
    rates = ingest.mortgage_rates()
    assert rates["date"].min() == pd.Timestamp("2003-01-31")
    assert rates["date"].max() == pd.Timestamp("2023-07-31")
    assert len(rates) == 247


def test_crosswalk_covers_every_large_metro():
    report = validate.crosswalk_report()
    assert report["top100"] == 1.0
    assert report["overall"] > 0.94


def test_market_returns_reproduce_known_long_run_averages():
    """Shiller equity ~9-10%/yr nominal, bonds ~5%. A convention slip breaks this."""
    mkt = ingest.market_returns()
    assert mkt["equity_return"].mean() * 12 == pytest.approx(0.0995, abs=0.01)
    assert mkt["bond_return"].mean() * 12 == pytest.approx(0.048, abs=0.01)


def test_permits_parse_both_upstream_formats_consistently():
    perm = ingest.permits()
    by_year = perm.groupby("year")["total"].sum()
    assert set(by_year.index) == set(range(2013, 2025))
    # 2018 is fixed-width text, 2019 is .xls. A parser break shows as a cliff.
    assert 0.7 < by_year.loc[2019] / by_year.loc[2018] < 1.4
    assert (perm["units_1"] <= perm["total"]).all()
