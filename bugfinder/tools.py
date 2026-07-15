"""File and shell tools the agent can call, sandboxed to a single working directory.

Every path the model supplies is resolved and checked to stay inside `root` —
the model's tool inputs are untrusted, so a `read_file("../../etc/passwd")` must
not escape. `run_tests` runs a command inside `root` with a timeout.
"""

from __future__ import annotations

import subprocess
from pathlib import Path

# JSON schemas advertised to the model. Descriptions say *when* to call each
# tool, which matters on Fable 5 (it reaches for tools conservatively).
TOOL_SPECS = [
    {
        "name": "list_dir",
        "description": "List files and directories under a path (relative to the repo root). "
        "Call this first to see what the project contains.",
        "input_schema": {
            "type": "object",
            "properties": {"path": {"type": "string", "description": "Directory, e.g. '.' or 'src'"}},
            "required": ["path"],
        },
    },
    {
        "name": "read_file",
        "description": "Read a text file's full contents. Call before editing so you edit against the real code.",
        "input_schema": {
            "type": "object",
            "properties": {"path": {"type": "string"}},
            "required": ["path"],
        },
    },
    {
        "name": "write_file",
        "description": "Overwrite (or create) a file with the given contents. Use to apply a fix or add a test file.",
        "input_schema": {
            "type": "object",
            "properties": {"path": {"type": "string"}, "content": {"type": "string"}},
            "required": ["path", "content"],
        },
    },
    {
        "name": "run_tests",
        "description": "Run a shell command in the repo root (e.g. 'python -m pytest -q'). "
        "Use it to reproduce the bug before fixing and to confirm your fix + regression test pass after.",
        "input_schema": {
            "type": "object",
            "properties": {"command": {"type": "string"}},
            "required": ["command"],
        },
    },
    {
        "name": "submit",
        "description": "Call ONLY when the fix is applied and a regression test that fails on the old code "
        "passes on the new code. Provide a short summary of the root cause and the fix.",
        "input_schema": {
            "type": "object",
            "properties": {"summary": {"type": "string"}},
            "required": ["summary"],
        },
    },
]


class Sandbox:
    def __init__(self, root: str | Path):
        self.root = Path(root).resolve()

    def _safe(self, rel: str) -> Path:
        p = (self.root / rel).resolve()
        if p != self.root and self.root not in p.parents:
            raise ValueError(f"path escapes sandbox: {rel}")
        return p

    def list_dir(self, path: str = ".") -> str:
        p = self._safe(path)
        if not p.exists():
            return f"(no such directory: {path})"
        entries = sorted(x.name + ("/" if x.is_dir() else "") for x in p.iterdir())
        return "\n".join(entries) or "(empty)"

    def read_file(self, path: str) -> str:
        p = self._safe(path)
        if not p.exists():
            return f"(no such file: {path})"
        return p.read_text(encoding="utf-8", errors="replace")

    def write_file(self, path: str, content: str) -> str:
        p = self._safe(path)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content, encoding="utf-8")
        return f"wrote {len(content)} chars to {path}"

    def run_tests(self, command: str, timeout: int = 120) -> str:
        try:
            proc = subprocess.run(
                command, shell=True, cwd=self.root, capture_output=True,
                text=True, timeout=timeout,
            )
        except subprocess.TimeoutExpired:
            return f"(command timed out after {timeout}s)"
        out = (proc.stdout or "") + (proc.stderr or "")
        return f"exit_code={proc.returncode}\n{out[-6000:]}"

    def dispatch(self, name: str, args: dict) -> str:
        """Route a tool_use block to the matching method."""
        fn = {
            "list_dir": lambda: self.list_dir(args.get("path", ".")),
            "read_file": lambda: self.read_file(args["path"]),
            "write_file": lambda: self.write_file(args["path"], args["content"]),
            "run_tests": lambda: self.run_tests(args["command"]),
        }.get(name)
        if fn is None:
            return f"(unknown tool: {name})"
        try:
            return fn()
        except Exception as e:  # surface tool errors to the model so it can adapt
            return f"ERROR: {e}"
