"""Effort sweep: run the full harness at several effort levels and tabulate
success rate vs. cost. This is the "capability/cost frontier" figure for a
report — does paying for more thinking actually buy more fixed bugs?

    python -m bugfinder.sweep [--tasks tasks] [--k 2] [--efforts low medium high]
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from .harness import run_all


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--tasks", default="tasks")
    ap.add_argument("--k", type=int, default=2)
    ap.add_argument("--efforts", nargs="+", default=["low", "medium", "high"],
                    choices=["low", "medium", "high", "xhigh", "max"])
    ap.add_argument("--mock", action="store_true",
                    help="pipeline check with the scripted mock agent (no API key)")
    ap.add_argument("--out", default="sweep_report.json")
    args = ap.parse_args()

    rows = []
    for effort in args.efforts:
        print(f"\n=== effort={effort} ===")
        report = run_all(args.tasks, k=args.k, effort=effort, mock=args.mock)
        rows.append(report)
        print(f"success {report['success_rate_mean']:.0%} "
              f"± {report['success_rate_stdev']:.2f}, "
              f"cost ${report['total_cost_usd']:.2f}")

    Path(args.out).write_text(json.dumps(rows, indent=2), encoding="utf-8")

    print("\neffort   success_rate   ±stdev   total_cost")
    for r in rows:
        print(f"{r['effort']:<8} {r['success_rate_mean']:<14.0%} "
              f"{r['success_rate_stdev']:<8.2f} ${r['total_cost_usd']:.2f}")
    print(f"\nFull results written to {args.out}")


if __name__ == "__main__":
    main()
