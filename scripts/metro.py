"""Per-metro evidence brief from the command line.

    python scripts/metro.py "Austin, TX"
    python scripts/metro.py austin --json
    python scripts/metro.py --list | head -20
    python scripts/metro.py "San Jose" --down-payment 0.10 --invest-return 0.05

The brief reports where a metro stands and what past buyers there experienced,
with each figure's source and weakness attached. It does not forecast and is not
advice; see the closing section of any brief for what it refuses to say.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from vintagerisk import report  # noqa: E402
from vintagerisk.tracks.t02_rent_vs_buy import BuyRentAssumptions  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("metro", nargs="?", help="metro name, e.g. 'Austin, TX' or 'austin'")
    parser.add_argument("--list", action="store_true", help="list available metros by size")
    parser.add_argument(
        "--compare", nargs="+", metavar="METRO",
        help="compare several metros side by side, with ranking persistence attached",
    )
    parser.add_argument(
        "--screen", action="store_true",
        help="list metros at or below --max-multiple, with a backtest of the same rule",
    )
    parser.add_argument("--max-multiple", type=float, default=15.0)
    parser.add_argument("--min-size-rank", type=int, default=200)
    parser.add_argument("--json", action="store_true", help="emit the brief as JSON")
    parser.add_argument("--down-payment", type=float, default=0.20)
    parser.add_argument("--invest-return", type=float, default=0.07)
    parser.add_argument("--maintenance", type=float, default=0.01)
    args = parser.parse_args()

    if args.list:
        metros = report.available_metros()
        for _, row in metros.iterrows():
            rent = "rent" if row["has_rent"] else "    "
            print(f"{row['size_rank']:>4}  {row['metro']:<34} {rent}  through {row['last_month']:%Y-%m}")
        return 0

    if args.compare:
        table = report.compare_metros(args.compare)
        if args.json:
            print(json.dumps({"comparison": table.to_dict(orient="records"),
                              "persistence": report.ranking_persistence()}, indent=2))
        else:
            print(table.to_string(index=False, float_format=lambda v: f"{v:,.2f}"))
            print()
            print("Ranking persistence:", report.ranking_persistence()["reading"])
        return 0

    if args.screen:
        hits = report.screen(
            max_price_to_rent=args.max_multiple, min_size_rank=args.min_size_rank
        )
        backtest = report.screen_backtest(
            max_price_to_rent=args.max_multiple, min_size_rank=args.min_size_rank
        )
        if args.json:
            print(json.dumps({"hits": hits.to_dict(orient="records"),
                              "backtest": backtest.to_dict(orient="records")}, indent=2))
            return 0
        print(f"{len(hits)} metros at or below {args.max_multiple:g}x annual rent\n")
        print(hits.to_string(index=False, float_format=lambda v: f"{v:,.2f}"))
        print("\nWhat this same rule delivered in the past:\n")
        print(backtest.to_string(index=False, float_format=lambda v: f"{v:,.3f}"))
        # Computed, never hardcoded: the gaps depend on --max-multiple, and a
        # fixed sentence would silently misdescribe any non-default screen.
        gaps = {row["cohort"]: row["win_rate_gap"] for _, row in backtest.iterrows()}
        described = ", ".join(
            f"{gap:.0%} for a {cohort[:4]} buyer" for cohort, gap in gaps.items()
        )
        print(
            f"\nWin-rate gap between picked and rejected: {described}.\n"
            "The rule discriminates when prices fall and barely at all when they rise."
        )
        return 0

    if not args.metro:
        parser.print_help()
        return 2

    assume = BuyRentAssumptions(
        down_payment=args.down_payment,
        invest_return=args.invest_return,
        maintenance=args.maintenance,
    )
    try:
        brief = report.metro_brief(args.metro, assume=assume)
    except report.MetroNotFound as exc:
        print(exc)
        print("\nRun with --list to see every metro.")
        return 1

    print(json.dumps(brief.to_dict(), indent=2) if args.json else brief.to_markdown())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
