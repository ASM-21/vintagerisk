"""Tests for the per-metro brief.

The brief is the part of this repo most likely to be read by someone who will not
read FINDINGS.md, so the tests here are as much about what it refuses to say as
about what it computes.
"""

import pytest
from conftest import needs_data

from vintagerisk import report
from vintagerisk.tracks.t02_rent_vs_buy import BuyRentAssumptions

pytestmark = needs_data


def test_resolves_an_exact_name():
    assert report.resolve_metro("Austin, TX") == "Austin, TX"


def test_resolves_a_loose_unique_name():
    assert report.resolve_metro("san jose") == "San Jose, CA"


def test_refuses_to_guess_between_same_named_metros():
    """Quietly returning Portland, ME to someone who meant Portland, OR is worse
    than an error, so ambiguity must raise and list the candidates."""
    with pytest.raises(report.MetroNotFound) as excinfo:
        report.resolve_metro("portland")
    assert "Portland" in str(excinfo.value)


def test_unknown_name_suggests_near_matches():
    with pytest.raises(report.MetroNotFound) as excinfo:
        report.resolve_metro("Austen TX")
    assert "Did you mean" in str(excinfo.value)


def test_brief_covers_every_section_for_a_large_metro():
    brief = report.metro_brief("San Diego, CA")
    assert brief.size_rank == 17
    for section in (
        "Where prices and rents stand",
        "How stretched it looks",
        "Affordability",
        "What happened to past buyers here",
        "Supply and regulation",
    ):
        assert brief.sections[section], f"{section} came back empty"


def test_brief_reaches_metros_the_population_file_omits():
    """San Diego, Tampa and Austin were absent from tracks 4 and 5 until the
    population-coverage fix; an empty supply section is how that was found."""
    for name in ("San Diego, CA", "Tampa, FL", "Austin, TX"):
        brief = report.metro_brief(name)
        assert brief.sections["Supply and regulation"], f"{name} has no supply data"


def test_every_line_names_its_source():
    brief = report.metro_brief("Austin, TX")
    for lines in brief.sections.values():
        for line in lines:
            assert line.track, f"{line.label} has no source"


def test_predictive_lines_carry_their_own_weakness():
    """A coefficient quoted without its R-squared turns a weak signal into a
    forecast, which is the specific misuse this brief exists to prevent."""
    brief = report.metro_brief("Austin, TX")
    stretch = brief.sections["How stretched it looks"]
    reversion = [line for line in stretch if "norm" in line.label]
    assert reversion, "expected a price-to-wage reversion line"
    assert "explains only" in reversion[0].caveat


def test_brief_states_what_it_will_not_claim():
    brief = report.metro_brief("Austin, TX")
    joined = " ".join(brief.notes).lower()
    assert "none of this is advice" in joined and "forecast" in joined
    assert "0.27" in " ".join(brief.notes)


def test_assumptions_change_the_historical_outcome_lines():
    """The brief must actually respond to the levers the CLI exposes."""
    base = report.metro_brief("Austin, TX")
    levered = report.metro_brief(
        "Austin, TX", assume=BuyRentAssumptions(down_payment=0.05, invest_return=0.10)
    )
    section = "What happened to past buyers here"
    assert [line.value for line in base.sections[section]] != [
        line.value for line in levered.sections[section]
    ]


def test_markdown_and_dict_agree_on_content():
    brief = report.metro_brief("Austin, TX")
    text = brief.to_markdown()
    payload = brief.to_dict()
    assert payload["metro"] in text
    assert set(payload["sections"]) == set(brief.sections)
