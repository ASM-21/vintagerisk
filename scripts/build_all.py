"""Run every track end to end and write results to ``results/``.

Usage::

    python scripts/build_all.py            # all tracks
    python scripts/build_all.py 2 3        # selected tracks

Each track writes one JSON file. ``scripts/check_claims.py`` reads those files
and verifies that every number quoted in FINDINGS.md and README.md still matches,
so a rerun that moves a coefficient cannot leave a stale claim in the prose.
"""

from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import matplotlib  # noqa: E402

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

# Imported under an alias: `vintagerisk.property.coverage` is also a name, and
# a bare `coverage` import binds whichever was seen last.
from vintagerisk import coverage as coverage_audit  # noqa: E402
from vintagerisk import (  # noqa: E402
    fetch,
    holdout,
    levers,  # noqa: E402
    specification,
    synthesis,
    validate,
)
from vintagerisk.tracks import t02_rent_vs_buy as t02  # noqa: E402
from vintagerisk.tracks import t03_stretch_reversion as t03  # noqa: E402
from vintagerisk.tracks import t04_t05_supply as t45  # noqa: E402
from vintagerisk.tracks import t06_owner_returns as t06  # noqa: E402
from vintagerisk.tracks import t07_falsification as t07  # noqa: E402
from vintagerisk.tracks import t08_crash_cohorts as t08  # noqa: E402
from vintagerisk.tracks import t09_affordability as t09  # noqa: E402
from vintagerisk.tracks import t10_price_to_wage as t10  # noqa: E402
from vintagerisk.tracks import t11_international as t11  # noqa: E402
from vintagerisk.tracks import t12_second_series as t12  # noqa: E402

RESULTS = ROOT / "results"
FIGURES = RESULTS / "figures"


def _write(name: str, payload: dict) -> None:
    RESULTS.mkdir(parents=True, exist_ok=True)
    path = RESULTS / f"{name}.json"
    path.write_text(json.dumps(payload, indent=2, default=_json_default))
    print(f"  wrote {path.relative_to(ROOT)}")
    # On GitHub Actions, also echo the payload into the job log as one line.
    # The results artifact expires and is not readable from every client, while
    # the log is; anyone reviewing a PR can then recover every number the build
    # produced, including the ones the prose and tables are checked against.
    if os.environ.get("GITHUB_ACTIONS") == "true":
        print(f"RESULT_JSON {name} " + json.dumps(payload, default=_json_default, separators=(",", ":")))


def _json_default(obj):
    if isinstance(obj, (np.integer,)):
        return int(obj)
    if isinstance(obj, (np.floating,)):
        return float(obj)
    if isinstance(obj, (np.bool_,)):
        return bool(obj)
    raise TypeError(f"not serialisable: {type(obj)}")


def track1() -> dict:
    print("track 1: ingestion + validation")
    checks = validate.run_checks()
    payload = {
        "coverage_audit": [
            {
                "frame": c.name,
                "covered": c.covered,
                "absences": c.absences,
                "unexplained": c.unexplained,
            }
            for c in coverage_audit.audit()
        ],
        "lever_audit": [
            {"name": r.name, "moved": r.moved, "expected_inert": r.expected_inert, "ok": r.ok}
            for r in levers.audit()
        ],
        "fmr_vs_zori": validate.fmr_vs_zori(),
        "stretch_vs_price_to_income": validate.stretch_vs_price_to_income(),
        "acs_vs_zori": validate.acs_vs_zori(),
        "splice": validate.splice_report(),
        "checks": [
            {"name": c.name, "passed": c.passed, "value": c.value, "detail": c.detail}
            for c in checks
        ],
        "n_passed": sum(c.passed for c in checks),
        "n_checks": len(checks),
        "crosswalk": validate.crosswalk_report(),
    }
    _write("track1_validation", payload)
    return payload


def track2() -> dict:
    print("track 2: rent vs buy")
    payload = t02.run()
    _write("track2_rent_vs_buy", payload)

    outcomes = t02.cohort_outcomes()
    fig, ax = plt.subplots(figsize=(7, 4.5))
    ax.scatter(
        outcomes["price_to_rent_at_purchase"],
        100 * outcomes["final_advantage_pct_of_price"],
        s=14,
        alpha=0.7,
    )
    ax.axvline(15, ls="--", lw=1, color="grey")
    ax.axhline(0, lw=1, color="black")
    ax.set_xlabel("price-to-rent multiple at purchase (June 2015)")
    ax.set_ylabel("owner minus renter, % of purchase price, by Oct 2024")
    ax.set_title("The 15x rule ranks metros; it does not decide who wins")
    fig.tight_layout()
    FIGURES.mkdir(parents=True, exist_ok=True)
    fig.savefig(FIGURES / "track2_price_to_rent_vs_advantage.png", dpi=150)
    plt.close(fig)
    return payload


def track3() -> dict:
    print("track 3: stretch and mean reversion")
    payload = t03.run()
    _write("track3_stretch_reversion", payload)

    obs = t03.build_observations()
    fig, axes = plt.subplots(1, 3, figsize=(12, 4), sharey=True)
    for ax, horizon in zip(axes, t03.HORIZONS, strict=True):
        table = t03.stretch_decile_table(obs, horizon)
        ax.bar(table["decile"], 100 * table["mean_fwd_excess_vs_year"], color="#4a6fa5")
        ax.axhline(0, lw=1, color="black")
        ax.set_title(f"{horizon}-year forward")
        ax.set_xlabel("stretch decile (1 = below trend)")
    axes[0].set_ylabel("excess real CAGR vs same-year mean, pp")
    fig.suptitle("Momentum at 3 years, reversion at 10, nothing at 5")
    fig.tight_layout()
    fig.savefig(FIGURES / "track3_stretch_deciles.png", dpi=150)
    plt.close(fig)
    return payload


def track45() -> dict:
    print("tracks 4 and 5: supply response and rent effect")
    payload = t45.run()
    _write("track45_supply", payload)
    return payload


def track6() -> dict:
    print("track 6: owner returns vs 60/40")
    payload = t06.run()
    _write("track6_owner_returns", payload)

    metros = t06.metro_returns()
    fig, ax = plt.subplots(figsize=(7, 4.5))
    ax.hist(100 * metros["levered_equity_cagr"], bins=30, alpha=0.85, color="#4a6fa5")
    ax.axvline(100 * payload["benchmark_6040_cagr"], color="crimson", lw=2, label="60/40")
    ax.set_xlabel("levered owner-equity CAGR, %, June 2015 to Oct 2024")
    ax.set_ylabel("metros")
    ax.legend()
    ax.set_title("Every metro is a different bet, and all of them were levered 5:1")
    fig.tight_layout()
    fig.savefig(FIGURES / "track6_levered_returns.png", dpi=150)
    plt.close(fig)
    return payload


def track7() -> dict:
    print("track 7: falsification")
    payload = t07.run()
    _write("track7_falsification", payload)
    return payload


def track8() -> dict:
    print("track 8: the 15x rule through the 2008 crash")
    payload = t08.run()
    _write("track8_crash_cohorts", payload)

    table = pd.DataFrame(payload["crash_cohorts"])
    fig, ax = plt.subplots(figsize=(7, 4.3))
    ax.bar(table["cohort"], 100 * table["win_rate_below_15x"], width=-0.38, align="edge",
           label="bought below 15x", color="#4a6fa5")
    ax.bar(table["cohort"], 100 * table["win_rate_at_or_above_15x"], width=0.38, align="edge",
           label="bought at or above 15x", color="#b5651d")
    ax.set_ylabel("% of metros where owning beat renting over 10 years")
    ax.set_title("The 15x rule did almost nothing in 2015, and almost everything in 2006")
    ax.legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(FIGURES / "track8_crash_cohorts.png", dpi=150)
    plt.close(fig)
    return payload


def track9() -> dict:
    print("track 9: affordability, decomposed into price and rate")
    payload = t09.run()
    _write("track9_affordability", payload)

    episodes = pd.DataFrame(payload["episodes"])
    episodes = episodes[episodes["episode"] != "full_2003_2023"]
    fig, ax = plt.subplots(figsize=(7.5, 4.3))
    x = np.arange(len(episodes))
    ax.bar(x, episodes["median_price_effect"], label="price effect", color="#4a6fa5")
    ax.bar(
        x,
        episodes["median_rate_effect"],
        bottom=episodes["median_price_effect"],
        label="rate effect",
        color="#b5651d",
    )
    ax.axhline(0, lw=1, color="black")
    ax.set_xticks(x)
    ax.set_xticklabels([e.replace("_", "\n") for e in episodes["episode"]], fontsize=8)
    ax.set_ylabel("change in required monthly payment, USD")
    ax.set_title("The 2010s were a price story; 2021-2023 was a rate story")
    ax.legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(FIGURES / "track9_affordability_decomposition.png", dpi=150)
    plt.close(fig)
    return payload


def track10() -> dict:
    print("track 10: price-to-wage mean reversion (the test track 3 could not run)")
    payload = t10.run()
    _write("track10_price_to_wage", payload)

    frame = t10.price_to_wage_panel()
    frame = frame.assign(ptw_exp=t10.expanding_deviation(frame, "log_ptw")).dropna(
        subset=["ptw_exp", "fwd_5y"]
    )
    frame["decile"] = pd.qcut(frame["ptw_exp"], 10, labels=False) + 1
    table = frame.groupby("decile")["fwd_5y"].mean()
    fig, ax = plt.subplots(figsize=(7, 4.3))
    ax.bar(table.index, 100 * table.to_numpy(), color="#4a6fa5")
    ax.axhline(0, lw=1, color="black")
    ax.set_xlabel("price-to-wage decile vs the metro's own past (1 = cheap)")
    ax.set_ylabel("mean forward 5y real price CAGR, %")
    ax.set_title("Stretched metros do grow more slowly, once the future is kept out of the norm")
    fig.tight_layout()
    fig.savefig(FIGURES / "track10_price_to_wage_deciles.png", dpi=150)
    plt.close(fig)
    return payload


def oos() -> dict:
    print("out-of-sample holdouts: would the signal have helped at the time?")
    payload = holdout.run()
    _write("holdout", payload)
    return payload


def track11() -> dict:
    print("track 11: international replication, 16 countries 1870-2015")
    payload = t11.run()
    _write("track11_international", payload)

    # Keys are ints in-process and strings after a JSON round-trip, so normalise
    # rather than assuming which side of the boundary this is running on.
    history = {int(k): v for k, v in payload["price_to_rent_history"]["median_by_decade"].items()}
    fig, ax = plt.subplots(figsize=(7.5, 4.2))
    decades = sorted(history)
    ax.plot(decades, [history[d] for d in decades], "o-", color="#4a6fa5")
    ax.axhline(15, ls="--", lw=1, color="crimson", label="the 15x rule")
    ax.set_xlabel("decade")
    ax.set_ylabel("median price-to-rent, 16 countries")
    ax.set_title("The 15x threshold used to be common and now almost never occurs")
    ax.legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(FIGURES / "track11_price_to_rent_history.png", dpi=150)
    plt.close(fig)
    return payload


def track12() -> dict:
    print("track 12: FMR growth and the wage denominator, tested against ACS 1-year")
    payload = t12.run()
    _write("track12_second_series", payload)
    lags = pd.DataFrame(payload["fmr_vs_acs"]["annual_by_lag"])
    fig, ax = plt.subplots(figsize=(7, 4.2))
    ax.bar(lags["lag_years"], lags["within_year_corr"], color="#4a6fa5", label="FMR year t vs ACS year t - lag")
    ax.axhline(
        payload["acs_vs_zori"]["annual_within_year_corr"],
        ls="--",
        color="crimson",
        lw=1.5,
        label="ACS vs ZORI, same year (2016-2019)",
    )
    ax.axhline(0, lw=1, color="black")
    ax.set_xlabel("lag, years")
    ax.set_ylabel("within-year correlation of annual rent growth")
    ax.set_title("FMR growth matches ACS growth from three years earlier, not the same year")
    ax.legend(fontsize=8)
    fig.tight_layout()
    FIGURES.mkdir(parents=True, exist_ok=True)
    fig.savefig(FIGURES / "track12_fmr_lag.png", dpi=150)
    plt.close(fig)
    return payload


def specs() -> dict:
    print("specification curves: fragility to analyst choices")
    payload = specification.run()
    _write("specification_curves", payload)
    return payload


def synth() -> dict:
    print("synthesis: laws vs regimes across tracks")
    payload = synthesis.run()
    _write("synthesis", payload)

    levels = pd.DataFrame(payload["levels"])
    ranks = pd.DataFrame(payload["ranks"])
    fig, (left, right) = plt.subplots(1, 2, figsize=(11, 4.2))
    left.plot(levels["cohort"], 100 * levels["owner_win_rate"], "o-", label="owner win rate")
    left.plot(
        levels["cohort"],
        100 * levels["share_beating_6040_unlevered"],
        "s-",
        label="metros beating 60/40",
    )
    left.set_ylabel("%")
    left.set_title("Levels: regime-dependent")
    left.legend(fontsize=8)
    right.plot(
        ranks["cohort"], -ranks["rho_multiple_vs_outcome"], "o-", label="rule ranks outcomes"
    )
    right.plot(ranks["cohort"], ranks["rho_vs_2015_ordering"], "s-", label="same metros still win")
    right.set_ylim(0, 1.05)
    right.set_ylabel("|Spearman rho|")
    right.set_title("Ranks: the rule holds, the answer does not")
    right.legend(fontsize=8)
    for ax in (left, right):
        ax.tick_params(axis="x", rotation=45)
    fig.tight_layout()
    fig.savefig(FIGURES / "synthesis_laws_vs_regimes.png", dpi=150)
    plt.close(fig)
    return payload


TRACKS = {"1": track1, "2": track2, "3": track3, "45": track45, "6": track6, "7": track7, "8": track8, "9": track9, "10": track10, "11": track11, "12": track12, "specs": specs, "oos": oos, "synth": synth}


def main(argv: list[str]) -> int:
    wanted = argv[1:] or list(TRACKS)
    wanted = ["45" if w in {"4", "5"} else w for w in wanted]
    print("fetching pinned sources...")
    fetch.fetch_all(verbose=False)
    for key in dict.fromkeys(wanted):
        if key not in TRACKS:
            print(f"unknown track {key!r}")
            return 2
        start = time.time()
        TRACKS[key]()
        print(f"  ({time.time() - start:.0f}s)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
