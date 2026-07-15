"""Turn a sweep_report.json into the report figure: success rate vs. cost per
effort level (two-panel bar/line chart).

    python -m bugfinder.plot [sweep_report.json] [-o sweep.png]
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")  # no display needed
import matplotlib.pyplot as plt


def plot_sweep(rows: list[dict], out: str) -> None:
    efforts = [r["effort"] for r in rows]
    rates = [r["success_rate_mean"] for r in rows]
    stdevs = [r["success_rate_stdev"] for r in rows]
    costs = [r["total_cost_usd"] for r in rows]
    mode = rows[0].get("mode", "live") if rows else "live"

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10, 4))

    ax1.bar(efforts, rates, yerr=stdevs, capsize=4, color="#4C72B0")
    ax1.set_ylim(0, 1.05)
    ax1.set_ylabel("success rate")
    ax1.set_xlabel("effort")
    ax1.set_title("Bug-fix success rate by effort")

    ax2.plot(costs, rates, "o-", color="#C44E52")
    for e, c, r in zip(efforts, costs, rates):
        ax2.annotate(e, (c, r), textcoords="offset points", xytext=(6, 4))
    ax2.set_xlabel("total cost (USD)")
    ax2.set_ylabel("success rate")
    ax2.set_ylim(0, 1.05)
    ax2.set_title("Capability / cost frontier")

    suffix = "  [MOCK — pipeline check]" if mode == "mock" else ""
    fig.suptitle(f"Agentic bug-finder sweep{suffix}")
    fig.tight_layout()
    fig.savefig(out, dpi=150)
    print(f"wrote {out}")


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("report", nargs="?", default="sweep_report.json")
    ap.add_argument("-o", "--out", default="sweep.png")
    args = ap.parse_args()

    rows = json.loads(Path(args.report).read_text(encoding="utf-8"))
    plot_sweep(rows, args.out)


if __name__ == "__main__":
    main()
