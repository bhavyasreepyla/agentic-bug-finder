"""Unit tests for the bug-finder's own infrastructure (no API calls).

Run from the project root:  python -m pytest tests -q
"""

import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from bugfinder.harness import _grade, run_task_once  # noqa: E402
from bugfinder.tools import Sandbox  # noqa: E402

TASKS = sorted(p for p in (ROOT / "tasks").iterdir() if (p / "task.json").exists())


@pytest.fixture()
def repo(tmp_path):
    work = tmp_path / "repo"
    shutil.copytree(ROOT / "tasks" / "median_bug" / "repo", work)
    return work


class TestSandbox:
    def test_read_and_list(self, repo):
        sb = Sandbox(repo)
        assert "calc.py" in sb.list_dir(".")
        assert "def median" in sb.read_file("calc.py")

    def test_write_roundtrip(self, repo):
        sb = Sandbox(repo)
        sb.write_file("new/nested.txt", "hello")
        assert sb.read_file("new/nested.txt") == "hello"

    @pytest.mark.parametrize("evil", ["../outside.txt", "../../x", "a/../../b"])
    def test_path_escape_blocked(self, repo, evil):
        sb = Sandbox(repo)
        with pytest.raises(ValueError):
            sb.write_file(evil, "nope")

    def test_run_tests_reports_exit_code(self, repo):
        sb = Sandbox(repo)
        out = sb.run_tests("python -c \"import sys; sys.exit(3)\"")
        assert out.startswith("exit_code=3")

    def test_dispatch_unknown_tool(self, repo):
        assert "unknown tool" in Sandbox(repo).dispatch("nuke", {})


class TestGrading:
    def test_buggy_repo_fails_grading(self, repo):
        grading = ROOT / "tasks" / "median_bug" / "grading" / "test_grading.py"
        assert _grade(repo, grading, "python -m pytest -q") is False

    def test_fixed_repo_passes_grading(self, repo):
        fix = ROOT / "tasks" / "median_bug" / "reference_fix" / "calc.py"
        shutil.copy(fix, repo / "calc.py")
        grading = ROOT / "tasks" / "median_bug" / "grading" / "test_grading.py"
        assert _grade(repo, grading, "python -m pytest -q") is True


class TestTaskSuiteCoherence:
    """Every task must: pass basic tests buggy, fail grading buggy, pass grading fixed."""

    @pytest.mark.parametrize("task_dir", TASKS, ids=lambda p: p.name)
    def test_task_is_coherent(self, task_dir, tmp_path):
        import json
        task = json.loads((task_dir / "task.json").read_text())
        work = tmp_path / "repo"
        shutil.copytree(task_dir / "repo", work)

        basic = subprocess.run(task["test_command"], shell=True, cwd=work,
                               capture_output=True)
        assert basic.returncode == 0, "basic tests must pass on the buggy repo"

        grading = task_dir / task["grading_file"]
        assert _grade(work, grading, task["test_command"]) is False, \
            "grading must fail on the buggy repo"

        for f in (task_dir / "reference_fix").rglob("*"):
            if f.is_file():
                dest = work / f.relative_to(task_dir / "reference_fix")
                shutil.copy(f, dest)
        assert _grade(work, grading, task["test_command"]) is True, \
            "grading must pass after the reference fix"


class TestMockEndToEnd:
    @pytest.mark.parametrize("task_dir", TASKS, ids=lambda p: p.name)
    def test_mock_run_succeeds(self, task_dir):
        result = run_task_once(task_dir, mock=True)
        assert result["submitted"] is True
        assert result["grading_passed"] is True
        assert result["success"] is True
        assert result["usage"]["cost_usd"] == 0.0
