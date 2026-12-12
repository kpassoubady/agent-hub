# Run Feedback Guide

A practical guide to `run-feedback` — what problem it solves, why every check it runs is mechanical, and how its output gets from a single run into something the hub might eventually act on.

## The problem: a drift loop that never fired

The hub has documented a `learning/` directory pattern since `v0.2.0` — `patterns.md`, `selectors.md`, `failures.md`, meant to carry cross-run knowledge forward. Across 21 real chain runs analysed in the retrospective (`llm-context/todos/2026-08-27-run-retrospective-and-feedback-skill.md`), those directories were **never once populated**. Capture depended on a human noticing a surprise and writing it down; nobody did, so the loop never closed.

The same retrospective found three concrete defects that a human reading the final checkpoint had every opportunity to catch and didn't:

- **Verification theatre.** A CI step grepped a directory that didn't exist, so its `!`-inverted exit passed vacuously forever. A coverage `--include` list was built file-by-file and quietly omitted the one untested file. An assertion helper (`assertInventoried`, `withCapability`) was imported by zero production code paths — the test proved the helper existed, not that anything used it.
- **Duplication.** The same 7 acceptance criteria appeared four times across one run's artifacts, and `06-coverage.md`/`07-validator.md` verified identical evidence with diverging numbers — three different test totals in one file, `74.6%` vs `75%` branch coverage for the same run.
- **State files that couldn't have supported resume.** `loop-state.jsonl` entries for six different iterations shared one timestamp, meaning they were written retroactively, in a batch, after the fact.

`run-feedback` exists to catch this class of thing automatically, at the point the human is already looking — not to add a fourth thing nobody reads.

## Mechanical only — never a self-assessed quality score

Every check `run-feedback-analyzer` runs reduces to a grep, count, timestamp difference, or diff. It never scores a run's "quality," and it never grades its own chain's work.

This mirrors a rule `loop-engine` already enforces one level down: **the agent that did the work is too generous grading its own output**, so a loop's verifier must be a separate agent, a hard test, or a measurable condition — never the executor judging itself. `run-feedback` applies the same logic one layer up. If it let itself write "the researcher's analysis was thorough" or "the implementation looks clean," it would be the chain's own agents vouching for each other's work through a new file, which is exactly the failure mode verification theatre already demonstrated: a plausible-looking artifact of enforcement, standing in for enforcement.

So the design constraint is absolute: if a check can't be reduced to a command whose output is the answer, it does not belong in this agent.

## What it checks

The full table, from `agents/run-feedback-analyzer.md`:

| Check | What it does | What it's catching |
|---|---|---|
| **Gate enforceability** | For every PASS gate, does the report for its named owner record a positive result and captured negative control? | An unowned or unenforced gate, including orchestrator-owned gates |
| **Orphan code** | `grep`s every new exported symbol for a non-test caller | An enforcement helper called by nothing |
| **Coverage-scope bias** | Diffs the coverage tool's include-list against files actually on disk in scoped dirs | A coverage list that quietly excludes the one untested file |
| **Threshold drift** | Requirements-stated thresholds vs. the project's configured thresholds | A documented-but-not-configured threshold |
| **Duplication ratio** | Word count per artifact, plus overlap against upstream artifacts | Acceptance criteria restated four times |
| **Acceptance outcomes** | Count final per-criterion `PASS`, `PARTIAL`, `FAIL`, `UNCOVERED`, `PENDING`, and `NOT_APPLICABLE` verdicts | The actual outcome distribution |
| **Evidence markers** | Count marker matches in PASS evidence and rows scanned, separately from verdict counts | An overclaimed PASS; a clean scan is not a pass result |
| **Evidence sources** | Count `mock`, `local_infrastructure`, `platform_preview`, `live_integration`, `static_analysis`, and `manual_review` evidence items | What environment produced evidence |
| **Run events** | Check event schema/sequence, count retroactive-write signals (VERIFY completions from different iterations of one loop point sharing a timestamp, zero-elapsed agent invocations), and derive run, stage, agent, human-wait, verification, retry, and final-disposition facts when paired events exist | State drift, after-the-fact logs, and unavailable timing |
| **Config gating** | Was `00-config-resolved.md` present, and does its shape match which builders actually ran? | A backend-only project that still spawned frontend-builder |
| **Cost vs. complexity** | Artifact word count ÷ (files changed + acceptance-criterion count) | An outlier run relative to this project's own history |
| **Retry productivity** | Per loop point, did any criterion's outcome rank higher (`FAIL` = `UNCOVERED` < `PENDING` < `PARTIAL` < `PASS`) between iterations, with none ranking lower? | A loop spinning without changing which criteria pass |
| **Landed vs. claimed** | Every file a builder summary claims changed — does `git status`/`git diff --stat` agree? | A summary describing work that isn't on disk |

The scorecard keeps mechanical gate and evidence-integrity checks, then adds explicit outcome and timing measurements. It doesn't replace the validator's gates; it reports whether the evidence and state artifacts needed to inspect them are present.

## Versioned events and scorecard

New runs use the append-only [`run-events.jsonl` contract](../skills/loop-engine/run-event-contract.md) for stage and loop transitions, agent invocation boundaries, human checkpoint waits/resolutions, verification outcomes, and run completion. It records timestamps at the transition and uses a per-run sequence for ordering. The scorecard's time-to-PR-ready ends at `handoff_prepared`, before the scorecard itself runs; human wait, agent invocation elapsed time, stage duration, verification duration, retries, and final disposition remain separate measurements.

The handoff scorecard counts final criterion outcomes (`PASS`, `PARTIAL`, `FAIL`, `UNCOVERED`, `PENDING`, and `NOT_APPLICABLE`) separately from accepted-gap IDs, evidence-marker scans, and evidence-source counts. A marker-free report is not evidence that every criterion passed. Evidence identifies mocks, local infrastructure, platform previews, or live integrations; missing external environments remain pending/partial and secret values are never recorded.

Older `loop-state.jsonl` and differently shaped reports are legacy inputs. They remain unchanged and readable; explicit one-row-per-criterion verdicts in an older validator report may still be counted and labeled `legacy_report`. The analyzer reports unavailable fields rather than rejecting the run, inventing timestamps, or treating missing evidence as a pass. A run resumed from legacy state captures only forward events, not a fabricated complete history.

New timing and state fields follow the [Run Event Contract](../skills/loop-engine/run-event-contract.md). Agent invocation elapsed time is reported separately from human checkpoint wait; parallel invocations may overlap and are not CPU-time measurements. Each scorecard reports its tier, project shape, execution mode, and history coverage so unlike runs are not presented as one baseline.

## Output contract: Part A and Part B

The agent writes one file, `<state-dir>/08-feedback.md`, in two parts with different audiences and different constraints.

**Part A — the run scorecard**, capped at roughly 600 words: one row per check, a computed result or N/A, and at most one sentence of context. No narrative retrospective. Criterion outcome counts, evidence-marker checks, and evidence-source counts are separate. Legacy or incomplete logs remain readable and are labeled `legacy`, `forward_only`, or unavailable; the agent does not infer missing events or reject the run. A one-run scorecard is sample size `n=1`, not a longitudinal baseline.

**Part B — hub change proposals**, zero or more entries in a fixed `F-00N` format: severity, target file and version, the exact mechanical evidence (a `grep` result, a diff, a count — not a paraphrase), a recurrence count, the proposed change, and a mandatory **Counter-argument** field. An entry without a populated counter-argument is not written at all.

The counter-argument requirement exists because a mechanical-findings generator is still a plausibility generator once it starts proposing changes — every finding is real, computed data, but "this data implies the hub should change X" is a judgment call, and the cheapest defense against a skill talking itself into hub churn is to force it to also state the best argument against its own proposal. In the one real run this shipped against (InvoiceGen, `test-foundation-and-cloudflare-compatibi`), 3 of 4 findings carried a counter-argument suggesting the actual gap was enforcement of an existing rule, not a new rule — exactly the kind of signal a recurrence gate is supposed to weigh before anyone edits a hub file.

`Recurrence` always reads "1 run" here — this agent has no visibility into other runs. Counting recurrence across runs is `hub-improve-analyzer`'s job, not this agent's; see "Consuming the inbox: `hub-improve`" below.

## When it runs

Two automatic trigger points, both immediately before a checkpoint's hand-off summary is shown — not as a separate wall of text the human has to go find:

- **`feature-factory` Step 7**, before Checkpoint 3.
- **`adaptive-engine` Phase 3**, before Checkpoint 2 — but only if the graph actually ran a validator node, since several checks read its coverage report and have nothing to check against without one.

Both callers fold Part A into their existing hand-off summary as one more section. Neither pauses or fails because of anything `run-feedback` finds — that enforcement already happened upstream, in `test-verifier`/`validator`.

It's also invocable standalone: `/run-feedback <state-dir>`, for a retroactive check or a run that predates this skill. It requires `07-validator.md` (or the graph-engine equivalent) to already be present — several checks have nothing to read before that point.

## The inbox, and the fallback when the hub isn't local

When the hub's root is discoverable locally (the directory containing `agents/`, `skills/`, `VERSION`), `run-feedback-analyzer` writes Part B — Part B only, not the scorecard — to `llm-context/feedback/inbox/<project>-<feature-slug>-<date>.md` under that root.

When it isn't discoverable — a common case, since the hub is usually installed into `~/.claude/` with no back-pointer to where it was cloned from — the agent doesn't fail or guess a path. It prints the exact file Part B would have been written to and a copy command the user can run once they know where their hub lives. Losing the inbox entry silently would recreate the same failure mode as the never-populated `learning/` directories: a capture mechanism that only works when nothing gets in its way.

## Consuming the inbox: `hub-improve`

`run-feedback` is the producer side. The consumer is `hub-improve` (shipped in `v0.15.0`), a standalone skill the hub maintainer invokes with `/hub-improve`. It is never wired into a project's automatic run, because its value comes from findings accumulating across runs. Its `hub-improve-analyzer` agent reads the inbox, clusters findings by target file and underlying behaviour, and recomputes recurrence itself by counting distinct source runs, since every entry's own `Recurrence` line says "1 run" by construction. A cluster becomes a proposal candidate only if it recurs across **at least two independent runs**, or is a single severity-`high` finding whose evidence the analyzer re-verifies that pass. That threshold is deliberate: this guide's one real inbox entry showed 3 of 4 findings carrying a counter-argument suggesting the fix was enforcement of an existing rule rather than a new rule — precisely the kind of single-run noise a recurrence gate exists to filter before any hub file gets touched.

This closes the loop the `learning/` directories were meant to close in `v0.2.0` and never did, because capture there was manual. `run-feedback` makes capture automatic. Consumption stays deliberate: the maintainer chooses when to run `hub-improve`, and a human approves every change it makes.

> **Nothing in the hub auto-edits agent or skill files.** `run-feedback` only writes findings to a run's own state directory and, when possible, the inbox. `hub-improve-analyzer` only writes `llm-context/feedback/hub-improve-report.md`. `hub-improve` presents its candidates one at a time, and the human applies, rejects, or defers each. Only an approved candidate edits a hub file, with a version bump and a `CHANGELOG.md` entry. Rejected entries move to `inbox/rejected/`, and deferred entries stay in the inbox for a future run to pair with.

## See also

- [`agents/run-feedback-analyzer.md`](../agents/run-feedback-analyzer.md) — the agent, full check table and output contract
- [`skills/run-feedback/SKILL.md`](../skills/run-feedback/SKILL.md) — the orchestrating skill
- [`skills/hub-improve/SKILL.md`](../skills/hub-improve/SKILL.md) and [`agents/hub-improve-analyzer.md`](../agents/hub-improve-analyzer.md) — the inbox consumer and its analyzer
- [`diagrams/07-run-feedback.md`](../diagrams/07-run-feedback.md) — the flow, from a run's artifacts through the scorecard, the inbox, and `hub-improve`'s per-candidate approval
- [`skills/loop-engine/SKILL.md`](../skills/loop-engine/SKILL.md) — the "verifier separate from executor" principle this guide's mechanical-only section borrows
- `llm-context/todos/2026-08-27-run-retrospective-and-feedback-skill.md` §8 — the original proposal and the real defects that motivated it
