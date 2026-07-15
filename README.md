# Agentic Bug-Finder

> Why this exists, design rationale, honest limitations, and cost expectations: **[DESIGN.md](DESIGN.md)**

## Live results (2026-07-08, `--backend cli`, effort=high, k=1)

| task | success | agent turns | equiv. API cost |
|---|---|---|---|
| median_bug | ✅ | 9 | $0.99 |
| mutable_default | ✅ | 14 | $1.23 |
| scheduler_overlap | ✅ | 14 | $1.29 |

**3/3 fixed**, each graded against a held-out test the agent never saw. Run on a
Claude subscription via the `claude -p` backend (zero marginal cost; the cost
column is the CLI's equivalent-API-cost estimate). Next milestone: harder,
multi-file tasks where success rate drops below 100% and the effort sweep gets
interesting.

An LLM agent (Claude Fable 5) that, given a bug report and a code repository,
**reproduces the bug, fixes the root cause, writes a regression test, and verifies
it passes** — driven by a real tool-use loop. Ships with an evaluation harness that
measures a **success rate across a set of tasks**, using held-out grading tests the
agent never sees.

The evaluation/verification layer is the point. "It fixed one bug once" is a demo;
"it fixes N% of a task suite, verified by tests it couldn't peek at" is a result you
can put in a report.

## How it works

```
harness  ──copies repo to temp──▶  agent (tool loop)  ──▶  submit
   │                                  ├─ list_dir / read_file / write_file
   │                                  └─ run_tests   (pytest in the sandbox)
   └──after agent finishes──▶ inject HELD-OUT grading test ──▶ pass/fail
```

- **`bugfinder/agent.py`** — the manual agentic loop (reproduce → fix → regression test → submit).
- **`bugfinder/tools.py`** — sandboxed file + shell tools; every model-supplied path is checked to stay inside the repo.
- **`bugfinder/harness.py`** — runs the agent over `tasks/`, grades each with a hidden test, reports success rate ± stdev and cost.
- **`bugfinder/sweep.py` / `bugfinder/plot.py`** — effort sweep and the success-vs-cost figure.
- **`bugfinder/mock.py`** — scripted agent for offline pipeline runs (`--mock`).
- **`bugfinder/client.py`** — model config + token/cost tracking, with Fable 5's refusal-fallback to Opus 4.8 enabled by default.
- **`tests/`** — 15 pytest tests: sandbox escape-blocking, grading correctness, task-suite coherence, mock end-to-end.

## Setup

```bash
pip install -r requirements.txt
export ANTHROPIC_API_KEY=sk-ant-...    # or: ant auth login (not needed for --mock)
```

## Run it live with NO API key — the `claude -p` backend

If you use Claude Code (Pro/Max subscription), the harness can drive Claude
headlessly through the CLI instead of the SDK — real frontier-model runs at
zero marginal cost, billed to your existing subscription:

```bash
python -m bugfinder.harness --backend cli --k 1 --out live_report.json
```

`--backend cli` swaps my scaffold's agent loop for Claude Code itself running
inside the sandboxed repo copy (file tools + Bash restricted to python/pytest).
The held-out grading is unchanged, so `api` vs `cli` results are directly
comparable — my ~80-line loop vs. Anthropic's production harness on the same
tasks is itself an interesting baseline comparison.

## Try it offline — no model at all

Mock mode runs the ENTIRE pipeline (sandbox tools → test execution → grading →
report → figure) with a scripted agent that applies each task's `reference_fix/`.
It validates plumbing and demos the project; reports are labeled `"mode": "mock"`.

```bash
python -m pytest tests -q                       # 15 infrastructure tests
python -m bugfinder.harness --mock --k 2        # full harness, $0
python -m bugfinder.sweep --mock                # full sweep → sweep_report.json
python -m bugfinder.plot sweep_report.json      # → sweep.png (the report figure)
```

## Run

Single repo, no grading:

```bash
python -m bugfinder.cli tasks/median_bug/repo \
  "median() is wrong for even-length lists" "python -m pytest -q"
```

Full evaluation over `tasks/` (this is the interesting one):

```bash
python -m bugfinder.harness                 # 1 run per task, effort=high
python -m bugfinder.harness --k 3           # 3 runs/task → success rate ± stdev
python -m bugfinder.harness --effort medium --out report.json
```

Effort sweep — the capability/cost frontier (success rate vs. $ spend per effort level):

```bash
python -m bugfinder.sweep --k 2 --efforts low medium high
# → table: effort | success_rate | ±stdev | total_cost, plus sweep_report.json
```

Token usage and estimated cost are tracked per run (`bugfinder/client.py::Usage`)
and reported per task and per sweep row.

## Task suite

| Task | Bug class |
|---|---|
| `median_bug` | wrong algorithm branch (even-length median) |
| `mutable_default` | shared mutable default argument leaking state across instances |
| `scheduler_overlap` | inclusive-vs-exclusive boundary in interval overlap (back-to-back bookings rejected) |

All three are verified coherent: the buggy repo passes its basic tests, fails the
held-out grading test, and a correct fix passes both.

## Adding a task (how to grow this into a real benchmark)

Create `tasks/<name>/` with:

```
tasks/<name>/
  task.json            # bug_report, test_command, grading_file
  repo/                # the buggy project (agent works on a copy of this)
  grading/test_*.py    # held-out test — proves the fix without the agent seeing it
```

Point it at snapshots of real open-source bugs (a commit that introduced a bug +
the fixing commit's test) and you have a SWE-bench-style micro-benchmark.

## Ideas to extend (thesis-grade)

- ~~Run each task K times and report variance~~ → done: `--k`.
- ~~Sweep effort and plot success vs. cost~~ → done: `bugfinder/sweep.py`.
- ~~Log token usage / cost-per-fix~~ → done: `Usage` in `client.py`.
- Point tasks at snapshots of real open-source bugs (bug-introducing commit as
  `repo/`, the fixing commit's test as `grading/`) for a SWE-bench-style benchmark.
- Add a second "reviewer" agent that must approve the diff before `submit` counts.
- Plot the sweep output (success vs. cost per effort level) for the report figure.
