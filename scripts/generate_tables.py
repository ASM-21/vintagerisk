"""Generate the FINDINGS tables from ``results/`` so prose cannot drift.

``scripts/check_claims.py`` guards individual numbers, but the tables in
FINDINGS.md were typed by hand. A table has dozens of cells and only the few
registered as claims were protected; the rest could go stale silently after any
rerun, which is the exact failure mode the claims file exists to prevent.

This script rebuilds each generated table in place, between HTML comment markers:

    <!-- table:track9_episodes -->
    ...generated content...
    <!-- endtable -->

Run ``python scripts/generate_tables.py`` to rewrite, or ``--check`` to verify
without writing, which is what CI does. A drifted table then fails the build
rather than misinforming a reader.
"""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results"
FINDINGS = ROOT / "FINDINGS.md"


def _load(name: str) -> dict:
    return json.loads((RESULTS / name).read_text())


def _fmt(value, spec: str) -> str:
    if value is None:
        return "n/a"
    if spec == "pct0":
        return f"{value:.0%}"
    if spec == "pct1":
        return f"{value:.1%}"
    if spec == "usd":
        return f"{'-' if value < 0 else '+'}${abs(value):,.0f}"
    if spec == "f2":
        return f"{value:.2f}"
    if spec == "f3":
        return f"{value:.3f}"
    if spec == "f4":
        return f"{value:+.4f}"
    if spec == "int":
        return f"{value:,.0f}"
    return str(value)


def _table(headers: list[str], rows: list[list[str]]) -> str:
    lines = ["| " + " | ".join(headers) + " |"]
    lines.append("|" + "|".join(["---"] * len(headers)) + "|")
    for row in rows:
        lines.append("| " + " | ".join(row) + " |")
    return "\n".join(lines)


def track9_episodes() -> str:
    data = _load("track9_affordability.json")["episodes"]
    labels = {
        "bubble_2003_2006": "Bubble 2003-2006",
        "crash_2006_2011": "Crash 2006-2011",
        "zirp_2011_2021": "ZIRP 2011-2021",
        "tightening_2021_2023": "Tightening 2021-2023",
        "full_2003_2023": "Full 2003-2023",
    }
    rows = []
    for entry in data:
        rows.append(
            [
                labels.get(entry["episode"], entry["episode"]),
                _fmt(entry["median_pct_change"], "pct0"),
                _fmt(entry["median_price_effect"], "usd"),
                _fmt(entry["median_rate_effect"], "usd"),
                _fmt(entry["median_price_share"], "pct0"),
                f"{entry['metros_where_rate_dominates']} / {entry['n_metros']}",
            ]
        )
    return _table(
        ["Episode", "Payment change", "Price effect", "Rate effect", "Price share", "Rate dominates"],
        rows,
    )


def track9_ratio() -> str:
    data = _load("track9_affordability.json")["ratio_episodes"]
    rows = []
    for entry in data:
        rows.append(
            [
                entry["window"],
                _fmt(entry["ratio_start"], "f3"),
                _fmt(entry["ratio_end"], "f3"),
                _fmt(entry["price_effect"], "f3"),
                _fmt(entry["rate_effect"], "f3"),
                _fmt(entry["wage_effect"], "f3"),
            ]
        )
    return _table(
        ["Window", "Ratio start", "Ratio end", "Price", "Rate", "Wage"], rows
    )


def track10_headline() -> str:
    data = _load("track10_price_to_wage.json")["headline_expanding_window"]
    rows = []
    for entry in data:
        rows.append(
            [
                f"{entry['horizon_years']} years",
                _fmt(entry["beta_per_log_point"], "f4"),
                f"[{entry['beta_ci_low']:+.3f}, {entry['beta_ci_high']:+.3f}]",
                _fmt(entry["r_squared"], "f3"),
                _fmt(entry["n_observations"], "int"),
            ]
        )
    return _table(["Horizon", "Beta per log point", "95% CI", "R²", "n"], rows)


def track8_cohorts() -> str:
    data = _load("track8_crash_cohorts.json")["crash_cohorts"]
    rows = []
    for entry in data:
        rows.append(
            [
                entry["cohort"],
                _fmt(entry["mortgage_rate"], "pct1"),
                _fmt(entry["median_multiple_at_purchase"], "f2") + "x",
                _fmt(entry["median_price_drawdown"], "pct1"),
                _fmt(entry["owner_win_rate"], "pct1"),
                _fmt(entry["win_rate_below_15x"], "pct1"),
                _fmt(entry["win_rate_at_or_above_15x"], "pct1"),
            ]
        )
    return _table(
        ["Cohort", "Rate", "Median multiple", "Median drawdown", "Owner won", "Below 15x", "At or above 15x"],
        rows,
    )


def track12_rerun() -> str:
    data = _load("track12_second_series.json")["track8_rerun"]["rows"]
    rows = []
    for entry in data:
        rows.append(
            [
                entry["cohort"],
                _fmt(entry["owner_win_rate_fmr"], "pct1"),
                _fmt(entry["owner_win_rate_acs"], "pct1"),
                _fmt(entry["rho_multiple_vs_outcome_fmr"], "f2"),
                _fmt(entry["rho_multiple_vs_outcome_acs"], "f2"),
                _fmt(entry["discrimination_gap_fmr"], "pct0"),
                _fmt(entry["discrimination_gap_acs"], "pct0"),
            ]
        )
    return _table(
        [
            "Cohort",
            "Owner won (FMR)",
            "Owner won (ACS)",
            "Rho (FMR)",
            "Rho (ACS)",
            "15x gap (FMR)",
            "15x gap (ACS)",
        ],
        rows,
    )


def track12_lags() -> str:
    payload = _load("track12_second_series.json")
    rows = [
        [
            f"FMR year t vs ACS year t-{entry['lag_years']}",
            _fmt(entry["within_year_corr"], "f2"),
            _fmt(entry["n_pairs"], "int"),
        ]
        for entry in payload["fmr_vs_acs"]["annual_by_lag"]
    ]
    zori = payload["acs_vs_zori"]
    rows.append(
        [
            "Benchmark: ZORI year t vs ACS year t",
            _fmt(zori["annual_within_year_corr"], "f2"),
            _fmt(zori["n_annual_pairs"], "int"),
        ]
    )
    return _table(["Comparison (annual growth, within year)", "Correlation", "Metro-years"], rows)


def composition() -> str:
    data = _load("synthesis.json")["composition_robustness"]["rows"]
    rows = []
    for entry in data:
        rows.append(
            [
                entry["finding"],
                _fmt(entry["full"], "f4"),
                _fmt(entry["balanced"], "f4"),
                "yes" if entry["survives"] else "**no**",
            ]
        )
    return _table(["Finding", "Full panel", "Balanced panel", "Verdict survives"], rows)


def track3_horizons() -> str:
    data = _load("track3_stretch_reversion.json")["horizons"]
    rows = []
    for entry in data:
        rows.append(
            [
                f"{entry['horizon_years']} years",
                _fmt(entry["beta_per_sigma"], "f4"),
                f"[{entry['beta_ci_low']:+.3f}, {entry['beta_ci_high']:+.3f}]",
                _fmt(entry["r_squared"], "f3"),
                _fmt(entry["n_observations"], "int"),
            ]
        )
    return _table(["Horizon", "Beta per log point", "95% CI", "R²", "n"], rows)


GENERATORS = {
    "track9_episodes": track9_episodes,
    "track9_ratio": track9_ratio,
    "track10_headline": track10_headline,
    "track8_cohorts": track8_cohorts,
    "track12_rerun": track12_rerun,
    "track12_lags": track12_lags,
    "track3_horizons": track3_horizons,
    "composition": composition,
}


def rewrite(text: str) -> tuple[str, list[str]]:
    """Replace every marked block. Returns the new text and the names it changed."""
    changed = []

    def replace(match: re.Match) -> str:
        name = match.group("name")
        if name not in GENERATORS:
            raise KeyError(f"no generator registered for table {name!r}")
        body = GENERATORS[name]()
        if body.strip() != match.group("body").strip():
            changed.append(name)
        return f"<!-- table:{name} -->\n{body}\n<!-- endtable -->"

    def guard(text: str) -> None:
        """A marker must never span another marker: that means an unmatched pair."""
        opens = [m.start() for m in re.finditer(r"<!-- table:\w+ -->", text)]
        closes = [m.start() for m in re.finditer(r"<!-- endtable -->", text)]
        if len(opens) != len(closes):
            raise ValueError(
                f"{len(opens)} table markers but {len(closes)} endtable markers; "
                "refusing to rewrite and risk deleting content"
            )
        for open_at, close_at in zip(opens, closes, strict=True):
            if not open_at < close_at:
                raise ValueError("table markers are interleaved or out of order")

    # The body may be EMPTY, which is how a new table is first added. Requiring a
    # newline on both sides made an empty pair fail to match, so the regex ran on
    # to the NEXT endtable and the substitution deleted everything in between.
    # That silently removed three whole sections of this document once.
    pattern = re.compile(
        r"<!-- table:(?P<name>\w+) -->\n(?P<body>.*?)<!-- endtable -->", re.DOTALL
    )
    guard(text)
    result = pattern.sub(replace, text)
    # A rewrite must never shrink the document by more than the tables it owns.
    if len(result) < len(text) * 0.75:
        raise ValueError(
            f"rewrite would cut the document from {len(text)} to {len(result)} bytes; "
            "refusing. This guard exists because a regex bug once deleted three sections."
        )
    return result, changed


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="verify without writing")
    args = parser.parse_args()

    if not RESULTS.exists():
        print("results/ missing; run scripts/build_all.py first")
        return 2

    original = FINDINGS.read_text()
    updated, changed = rewrite(original)
    found = set(re.findall(r"<!-- table:(\w+) -->", original))

    # A generator with no marker in the document is never verified by --check,
    # which would let a table silently stop being maintained. Treat that as a
    # failure rather than counting only what happens to be present.
    orphaned = sorted(set(GENERATORS) - found)
    if orphaned:
        print(f"generators with no marker in FINDINGS.md: {', '.join(orphaned)}")
        return 1

    if args.check:
        if changed:
            print(f"{len(changed)} generated table(s) are stale: {', '.join(changed)}")
            print("run `python scripts/generate_tables.py` to refresh")
            return 1
        print(f"all {len(found)} generated tables match the current results")
        return 0

    FINDINGS.write_text(updated)
    print(f"regenerated {len(found)} tables; {len(changed)} changed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
