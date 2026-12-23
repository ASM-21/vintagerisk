"""Regression tests for the table generator.

This tool once deleted three whole sections of FINDINGS.md. The cause was a
regex that required a non-empty table body: an empty marker pair, which is how a
new table is first added, failed to match as its own block, so the pattern ran on
to the NEXT endtable and the substitution removed everything in between. It went
unnoticed because the run reported success and the document still looked
plausible.

These tests exist so that cannot recur silently.
"""

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import generate_tables as gt  # noqa: E402


def _fake(monkeypatch, body="| a |\n|---|\n| 1 |"):
    monkeypatch.setitem(gt.GENERATORS, "demo", lambda: body)
    monkeypatch.setitem(gt.GENERATORS, "other", lambda: body)


def test_empty_marker_pair_does_not_swallow_the_document(monkeypatch):
    """The exact bug: an empty pair followed by real content and another table."""
    _fake(monkeypatch)
    text = (
        "# Title\n\n"
        "<!-- table:demo -->\n"
        "<!-- endtable -->\n\n"
        "## A section that must survive\n\nImportant prose.\n\n"
        "<!-- table:other -->\n"
        "old body\n"
        "<!-- endtable -->\n"
    )
    updated, _ = gt.rewrite(text)
    assert "A section that must survive" in updated
    assert "Important prose." in updated
    assert updated.count("<!-- endtable -->") == 2


def test_rewrite_is_idempotent(monkeypatch):
    _fake(monkeypatch)
    text = "<!-- table:demo -->\nstale\n<!-- endtable -->\n"
    once, changed_once = gt.rewrite(text)
    twice, changed_twice = gt.rewrite(once)
    assert once == twice
    assert changed_once == ["demo"] and changed_twice == []


def test_unbalanced_markers_refuse_to_rewrite(monkeypatch):
    _fake(monkeypatch)
    with pytest.raises(ValueError, match="endtable markers"):
        gt.rewrite("<!-- table:demo -->\nbody\n")


def test_out_of_order_markers_refuse_to_rewrite(monkeypatch):
    _fake(monkeypatch)
    with pytest.raises(ValueError, match="interleaved|out of order"):
        gt.rewrite("<!-- endtable -->\n<!-- table:demo -->\n")


def test_large_shrink_is_refused(monkeypatch):
    """A backstop independent of the regex: no rewrite may gut the document."""
    monkeypatch.setitem(gt.GENERATORS, "demo", lambda: "x")
    padding = "\n".join(f"line {i}" for i in range(400))
    text = f"<!-- table:demo -->\n{padding}\n<!-- endtable -->\n"
    with pytest.raises(ValueError, match="refusing"):
        gt.rewrite(text)


def test_unknown_marker_raises_rather_than_dropping_content(monkeypatch):
    _fake(monkeypatch)
    with pytest.raises(KeyError):
        gt.rewrite("<!-- table:nonexistent -->\nbody\n<!-- endtable -->\n")


def test_every_generator_has_a_marker_in_findings():
    """An orphaned generator is a table that quietly stopped being maintained."""
    import re

    text = (ROOT / "FINDINGS.md").read_text()
    markers = set(re.findall(r"<!-- table:(\w+) -->", text))
    assert set(gt.GENERATORS) == markers


def test_every_figure_build_all_draws_is_committed():
    """build_all.py drew track 12's figure but it was never committed, so
    results/figures on GitHub silently lacked it. Every savefig target must be
    tracked."""
    import re
    import shutil
    import subprocess
    from pathlib import Path

    root = Path(__file__).resolve().parents[1]
    if shutil.which("git") is None or not (root / ".git").exists():
        pytest.skip("not a git checkout")
    drawn = set(re.findall(r'savefig\(FIGURES / "([^"]+)"', (root / "scripts" / "build_all.py").read_text()))
    assert drawn, "found no savefig calls; the pattern needs updating"
    tracked = subprocess.run(
        ["git", "ls-files", "results/figures"], cwd=root, capture_output=True, text=True, check=True
    ).stdout.split()
    missing = sorted(drawn - {Path(p).name for p in tracked})
    assert not missing, f"figures drawn by build_all.py but not committed: {missing}"
