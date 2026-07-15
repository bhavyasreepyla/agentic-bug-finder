"""The agentic loop: give the model a bug report and a sandboxed repo, let it
work with tools until it calls `submit` (or hits the iteration cap)."""

from __future__ import annotations

from dataclasses import dataclass, field

from .client import Usage, create_message
from .tools import TOOL_SPECS, Sandbox

SYSTEM = """You are a debugging agent working inside a real code repository.

Your job, for the reported bug:
1. Reproduce it — read the relevant code and run the tests to see the failure.
2. Fix the root cause with the smallest change that fully solves it. Do not
   refactor unrelated code or add features.
3. Add a regression test that FAILS on the original code and PASSES after your
   fix. Put it in a new test file so you don't clobber existing tests.
4. Run the full test command and confirm everything passes.
5. Call `submit` with a short root-cause + fix summary.

Only call `submit` once the tests actually pass — never claim success you
haven't verified by running `run_tests`."""


@dataclass
class RunResult:
    submitted: bool
    iterations: int
    summary: str = ""
    transcript: list = field(default_factory=list)
    usage: dict = field(default_factory=dict)


def run_agent(repo_dir: str, bug_report: str, test_command: str,
              max_iters: int = 25, effort: str = "high") -> RunResult:
    sandbox = Sandbox(repo_dir)
    usage = Usage()
    user = (
        f"Bug report:\n{bug_report}\n\n"
        f"The test command for this project is: `{test_command}`\n"
        f"The repo root is your working directory. Start by exploring it."
    )
    messages = [{"role": "user", "content": user}]
    transcript: list = []

    for i in range(1, max_iters + 1):
        msg = create_message(system=SYSTEM, messages=messages, tools=TOOL_SPECS,
                             effort=effort, usage=usage)
        messages.append({"role": "assistant", "content": msg.content})

        tool_uses = [b for b in msg.content if b.type == "tool_use"]
        for b in msg.content:
            if b.type == "text" and b.text.strip():
                transcript.append(("assistant", b.text.strip()))

        if not tool_uses:
            # Model stopped without submitting — nudge it once, then give up.
            if msg.stop_reason == "end_turn":
                return RunResult(submitted=False, iterations=i,
                                 transcript=transcript, usage=usage.as_dict())
            continue

        results = []
        submitted = None
        for tu in tool_uses:
            transcript.append(("tool_call", {"name": tu.name, "input": tu.input}))
            if tu.name == "submit":
                submitted = tu.input.get("summary", "")
                results.append({"type": "tool_result", "tool_use_id": tu.id,
                                "content": "submission received"})
            else:
                out = sandbox.dispatch(tu.name, tu.input)
                transcript.append(("tool_result", out[:1000]))
                results.append({"type": "tool_result", "tool_use_id": tu.id, "content": out})

        messages.append({"role": "user", "content": results})

        if submitted is not None:
            return RunResult(submitted=True, iterations=i, summary=submitted,
                             transcript=transcript, usage=usage.as_dict())

    return RunResult(submitted=False, iterations=max_iters,
                     transcript=transcript, usage=usage.as_dict())
