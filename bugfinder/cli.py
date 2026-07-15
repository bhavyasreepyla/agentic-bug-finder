"""Run the agent once against a repo you point it at (no grading).

    python -m bugfinder.cli <repo_dir> "<bug report>" ["<test command>"]
"""

import sys

from .agent import run_agent


def main():
    if len(sys.argv) < 3:
        print(__doc__)
        sys.exit(1)
    repo_dir = sys.argv[1]
    bug_report = sys.argv[2]
    test_command = sys.argv[3] if len(sys.argv) > 3 else "python -m pytest -q"

    result = run_agent(repo_dir, bug_report, test_command)
    print(f"\nsubmitted={result.submitted}  iterations={result.iterations}")
    if result.summary:
        print(f"summary: {result.summary}")


if __name__ == "__main__":
    main()
