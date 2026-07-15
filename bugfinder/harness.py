"""Evaluation harness — the part that makes this a project rather than a demo.

For each task: copy the buggy repo to a temp dir, run the agent on it, then drop
in a held-out grading test the agent never saw and run it. Success = the grading
test passes AND the agent actually submitted.

Agents are stochastic, so each task can be run K times (`--k 3`); the report then
carries per-task success counts and an overall mean success rate with a standard
deviation across repeats. Token usage and $ cost are aggregated per run.

    python -m bugfinder.harness [--tasks tasks] [--k 1] [--effort high] [--out report.json]
"""

from __future__ import annotations

import argparse
import json
import shutil
import statistics
import subprocess
import tempfile
from pathlib import Path

from .agent import run_agent


def _grade(workdir: Path, grading_file: Path, test_command: str,
           grading_command: str | None = None) -> bool:
    """Inject the hidden grading test into the (possibly fixed) repo and run it.

    The grading file keeps its own extension, so non-Python task suites work
    (e.g. a `.pyla` grading script). `grading_command` may override how it is
    executed, with `{grading_file}` as the placeholder for the injected name;
    the default appends the file to `test_command` (the original behavior).
    """
    dest_name = "test_grading_holdout" + Path(grading_file).suffix
    shutil.copy(grading_file, workdir / dest_name)
    if grading_command:
        cmd = grading_command.format(grading_file=dest_name)
    else:
        cmd = f"{test_command} {dest_name}"
    proc = subprocess.run(cmd, shell=True, cwd=workdir, capture_output=True, text=True)
    return proc.returncode == 0


def run_task_once(task_dir: Path, effort: str = "high", mock: bool = False,
                  backend: str = "api") -> dict:
    task = json.loads((task_dir / "task.json").read_text())
    with tempfile.TemporaryDirectory() as tmp:
        workdir = Path(tmp) / "repo"
        shutil.copytree(task_dir / "repo", workdir)

        if mock:
            from .mock import run_mock_agent
            result = run_mock_agent(str(workdir), task_dir, task["test_command"])
        elif backend == "cli":
            from .cli_agent import run_cli_agent
            result = run_cli_agent(str(workdir), task["bug_report"],
                                   task["test_command"])
        else:
            result = run_agent(
                repo_dir=str(workdir),
                bug_report=task["bug_report"],
                test_command=task["test_command"],
                effort=effort,
            )
        passed = _grade(workdir, task_dir / task["grading_file"], task["test_command"],
                        grading_command=task.get("grading_command"))

    return {
        "task": task_dir.name,
        "submitted": result.submitted,
        "grading_passed": passed,
        "success": result.submitted and passed,
        "iterations": result.iterations,
        "summary": result.summary,
        "usage": result.usage,
    }


def run_all(tasks_root: str = "tasks", k: int = 1, effort: str = "high",
            mock: bool = False, backend: str = "api") -> dict:
    root = Path(tasks_root)
    task_dirs = sorted(p for p in root.iterdir() if (p / "task.json").exists())

    per_task = []
    all_runs = []
    for d in task_dirs:
        runs = [run_task_once(d, effort=effort, mock=mock, backend=backend)
                for _ in range(k)]
        all_runs.extend(runs)
        successes = sum(r["success"] for r in runs)
        per_task.append({
            "task": d.name,
            "k": k,
            "successes": successes,
            "success_rate": successes / k,
            "mean_iterations": statistics.mean(r["iterations"] for r in runs),
            "mean_cost_usd": round(statistics.mean(
                r["usage"].get("cost_usd", 0.0) for r in runs), 4),
            "runs": runs,
        })

    rates = [t["success_rate"] for t in per_task] or [0.0]
    total_cost = sum(r["usage"].get("cost_usd", 0.0) for r in all_runs)
    return {
        "mode": "mock" if mock else f"live:{backend}",
        "n_tasks": len(per_task),
        "k_per_task": k,
        "effort": effort,
        "success_rate_mean": round(statistics.mean(rates), 3),
        "success_rate_stdev": round(statistics.stdev(rates), 3) if len(rates) > 1 else 0.0,
        "total_cost_usd": round(total_cost, 4),
        "per_task": per_task,
    }


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--tasks", default="tasks")
    ap.add_argument("--k", type=int, default=1, help="repeats per task (variance estimate)")
    ap.add_argument("--effort", default="high",
                    choices=["low", "medium", "high", "xhigh", "max"])
    ap.add_argument("--mock", action="store_true",
                    help="run the scripted mock agent instead of the model — "
                         "exercises the full pipeline with no API key")
    ap.add_argument("--backend", default="api", choices=["api", "cli"],
                    help="api = Anthropic SDK (needs key); "
                         "cli = headless `claude -p` on your Claude subscription")
    ap.add_argument("--out", default=None, help="also write the full report to this JSON file")
    args = ap.parse_args()

    report = run_all(args.tasks, k=args.k, effort=args.effort, mock=args.mock,
                     backend=args.backend)
    if args.out:
        Path(args.out).write_text(json.dumps(report, indent=2), encoding="utf-8")

    print(json.dumps({k: v for k, v in report.items() if k != "per_task"}, indent=2))
    print("\ntask                      success   mean_iters  mean_cost")
    for t in report["per_task"]:
        print(f"{t['task']:<25} {t['successes']}/{t['k']:<7} "
              f"{t['mean_iterations']:<11.1f} ${t['mean_cost_usd']:.4f}")
    print(f"\nOverall: {report['success_rate_mean']:.0%} "
          f"± {report['success_rate_stdev']:.2f} across {report['n_tasks']} tasks "
          f"(k={report['k_per_task']}, effort={report['effort']}, "
          f"total ${report['total_cost_usd']:.2f}, mode={report['mode']})")
    if report["mode"] == "mock":
        print("NOTE: mock mode validates the pipeline, not the model — "
              "run without --mock for real results.")


if __name__ == "__main__":
    main()
