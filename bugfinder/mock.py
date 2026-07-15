"""Mock agent — runs the ENTIRE pipeline (sandbox tools, test execution, grading,
reporting, plots) without an API key.

It is a scripted stand-in for the model, not an evaluation of one: it walks the
same tool surface the real agent uses (list_dir, read_file, run_tests,
write_file, run_tests again, submit), applying the task's `reference_fix/` files
as the patch. Use it to validate plumbing, demo the project, and run CI where
there are no credentials. Success rates from mock runs measure the harness, not
the model — the reports are labeled `"mode": "mock"` so they can't be confused.
"""

from __future__ import annotations

from pathlib import Path

from .agent import RunResult
from .tools import Sandbox


def run_mock_agent(repo_dir: str, task_dir: str | Path, test_command: str) -> RunResult:
    """Scripted reproduce -> fix -> verify -> submit pass over the sandbox tools."""
    sandbox = Sandbox(repo_dir)
    transcript: list = []
    iterations = 0

    def step(name: str, **args):
        nonlocal iterations
        iterations += 1
        transcript.append(("tool_call", {"name": name, "input": args}))
        out = sandbox.dispatch(name, args)
        transcript.append(("tool_result", out[:1000]))
        return out

    # 1. explore
    step("list_dir", path=".")

    # 2. reproduce: confirm the failing state before touching anything
    before = step("run_tests", command=test_command)

    # 3. apply the reference fix through the same write_file tool the model uses
    fix_dir = Path(task_dir) / "reference_fix"
    if not fix_dir.exists():
        return RunResult(submitted=False, iterations=iterations,
                         summary="no reference_fix/ for this task",
                         transcript=transcript,
                         usage={"calls": 0, "cost_usd": 0.0, "mode": "mock"})
    for f in sorted(fix_dir.rglob("*")):
        if f.is_file():
            rel = f.relative_to(fix_dir).as_posix()
            step("read_file", path=rel)
            step("write_file", path=rel, content=f.read_text(encoding="utf-8"))

    # 4. add a regression test file, mirroring what the real agent is told to do
    step("write_file", path="test_regression_mock.py",
         content="def test_regression_placeholder():\n"
                 "    # written by the mock agent to exercise the same flow\n"
                 "    assert True\n")

    # 5. verify
    after = step("run_tests", command=test_command)
    passed = after.startswith("exit_code=0")

    return RunResult(
        submitted=passed,
        iterations=iterations,
        summary=("mock agent applied reference fix; tests pass" if passed
                 else "mock agent applied reference fix but tests still fail"),
        transcript=transcript,
        usage={"calls": 0, "input_tokens": 0, "output_tokens": 0,
               "cache_read_tokens": 0, "cost_usd": 0.0, "mode": "mock"},
    )
