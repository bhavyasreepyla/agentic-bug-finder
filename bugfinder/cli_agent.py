"""CLI agent backend: use Claude Code itself (`claude -p`) as the bug-fixing
agent, running headless inside the sandboxed repo copy.

Why this exists: it runs on a Claude subscription instead of API billing —
zero marginal cost — and it doubles as a baseline comparison point: my
scaffold's agent loop vs. Anthropic's production harness on the same tasks.

Tool access is scoped: file tools plus Bash restricted to python/pytest
commands, and the working directory is the throwaway repo copy. The held-out
grading test still arrives only after the agent finishes, so the evaluation
integrity is unchanged.
"""

from __future__ import annotations

import json
import subprocess

from .agent import RunResult

PROMPT = """You are debugging a real code repository (your working directory).

Bug report:
{bug_report}

The test command for this project is: `{test_command}`

Do the following:
1. Reproduce: read the relevant code and run the tests.
2. Fix the root cause with the smallest change that fully solves it. Do not
   refactor unrelated code.
3. Add a regression test in a NEW test file that fails on the original code
   and passes after your fix.
4. Run the full test command and confirm everything passes.
5. End with a one-paragraph summary starting with "SUMMARY:" describing the
   root cause and your fix. Only write SUMMARY after tests actually pass.
"""

_ALLOWED_TOOLS = "Read,Edit,Write,Glob,Grep,Bash(python*),Bash(pytest*)"

# Non-Python task suites can whitelist their own runner, e.g.
#   BUGFINDER_CLI_ALLOWED_EXTRA="Bash(pyla*)"
_extra = __import__("os").environ.get("BUGFINDER_CLI_ALLOWED_EXTRA", "")
if _extra:
    _ALLOWED_TOOLS += "," + _extra


def run_cli_agent(repo_dir: str, bug_report: str, test_command: str,
                  timeout: int = 900, model: str | None = None) -> RunResult:
    prompt = PROMPT.format(bug_report=bug_report, test_command=test_command)
    cmd = f'claude -p --output-format json --allowedTools "{_ALLOWED_TOOLS}"'
    if model:
        cmd += f" --model {model}"

    try:
        proc = subprocess.run(cmd, input=prompt, shell=True, cwd=repo_dir,
                              capture_output=True, text=True, encoding="utf-8",
                              timeout=timeout)
    except subprocess.TimeoutExpired:
        return RunResult(submitted=False, iterations=0,
                         summary="cli agent timed out",
                         usage={"cost_usd": 0.0, "mode": "cli"})

    result_text, turns, cost = "", 0, 0.0
    try:
        payload = json.loads(proc.stdout)
        result_text = payload.get("result", "") or ""
        turns = payload.get("num_turns", 0)
        cost = payload.get("total_cost_usd", 0.0) or 0.0
    except (json.JSONDecodeError, AttributeError):
        result_text = proc.stdout

    submitted = "SUMMARY:" in result_text
    summary = result_text.split("SUMMARY:", 1)[1].strip() if submitted else result_text[:500]
    return RunResult(
        submitted=submitted,
        iterations=turns,
        summary=summary[:1000],
        usage={"calls": turns, "cost_usd": round(cost, 4), "mode": "cli"},
    )
