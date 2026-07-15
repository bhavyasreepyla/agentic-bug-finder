# Design & Motivation

*Why this project exists, what it's trying to prove, and what it deliberately is not.*

## The idea

Most "I built an AI agent" projects stop at *it worked on one example*. The
interesting question — the one that separates a demo from research — is:
**how often does it work, on what kinds of bugs, at what cost?**

This project is a miniature version of how frontier labs actually evaluate
coding agents (SWE-bench and its descendants):

1. Give a model a **bug report and a real repository**, not a code snippet.
2. Give it **tools, not answers** — it must explore, reproduce, patch, and
   verify like an engineer, inside a sandbox.
3. Grade it against a **held-out test it never saw**, so it can't game the
   check by editing the tests it can see.
4. Report **success rate ± variance and dollar cost**, not a screenshot of one
   good run.

## Why each design decision

| Decision | Why |
|---|---|
| Manual agent loop (no framework) | The loop *is* the learning objective. ~80 lines in `agent.py` shows exactly what LangChain-style abstractions hide: message accumulation, parallel tool results in one user turn, stop-reason handling. |
| Held-out grading test | The single most important line of defense against reward hacking. The agent is graded on `grading/test_grading.py`, which is copied in *after* it finishes. |
| Hidden test also runs on the *fixed* repo, basic tests on the buggy one | A task is only valid if the bug is invisible to the tests the agent sees and visible to the ones it doesn't. `tests/test_pipeline.py::TestTaskSuiteCoherence` enforces this for every task, automatically. |
| Sandboxed tools with path-escape checks | Model output is untrusted input. Every `path` the model supplies is resolved and confined to the repo copy (`tools.py`); `../` traversal raises. |
| K repeats + stdev | Agents are stochastic. A 1-run "success rate" is an anecdote. |
| Token/cost tracking + effort sweep | The real engineering question is never "can the model do it" but "at what effort level does it stop being worth it." `sweep.py` produces that frontier. |
| Refusal fallback to Opus 4.8 | Fable 5's safety classifiers can false-positive on security-adjacent code work; the server-side fallback keeps a benign run from dying mid-benchmark. |
| Mock mode + reference fixes | The pipeline itself needs tests. The mock agent walks the same tool surface with a known-good patch, so CI can validate grading, sandboxing, and reporting with zero API spend. Mock results measure the harness, never the model. |

## What it demonstrates (for a resume / thesis conversation)

- Agentic tool-use loop implemented from the raw Messages API
- Evaluation methodology: held-out grading, variance, cost frontiers
- Security thinking: sandboxing untrusted model actions
- Software hygiene: the eval infrastructure has its own test suite (15 tests)

## Honest limitations — read before citing numbers

- **3 tasks is a methods demo, not a benchmark.** Conclusions about model
  capability need dozens of tasks minimum. The intended next step is snapshotting
  real open-source bug-fix commits (buggy parent commit as `repo/`, the fix
  commit's test as `grading/`).
- Tasks are single-file bugs in tiny repos; real-world difficulty comes from
  cross-file causality and large codebases.
- The sandbox is a *path* sandbox, not a process sandbox — `run_tests` executes
  arbitrary shell in the temp dir with your user's privileges. Fine for
  self-authored tasks; NOT safe for running untrusted task suites. Use a
  container for that.
- Cost accounting prices fallback-served tokens at Fable 5 rates (small
  overestimate) and ignores cache-write premiums (small underestimate).

## Production readiness

This is **research/portfolio grade, not production software** — by design.
What it would need to be production: process-level isolation (Docker) for test
execution, retry/resume for interrupted runs, parallel task execution, run
budget caps, structured logging, and a much larger task suite. None of that
changes the architecture; it hardens it.

## Cost expectations (live runs)

One task run is typically 6–20 model calls. At Fable 5 pricing ($10/$50 per
MTok) budget roughly **$0.50–$3 per task run** depending on effort; a full
`--k 3` sweep across 3 effort levels can reach tens of dollars. Start with
`--k 1 --effort medium` and read the cost column before scaling up.
