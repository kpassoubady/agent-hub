# Autonomy levels and batch mode

How `/feature-factory` (and `/adaptive-engine`) decide whether a human has to say "yes" at a checkpoint, and how a whole roadmap runs on a single approval.

The rule behind all of it: **a checkpoint is skipped only when the orchestrator can prove, with grep/count/diff on the run's own artifacts, that nothing in it needed a human.** It never asks an agent "is this safe to auto-approve?" — that would be the verification theatre the hub's mechanical gates exist to prevent.

## 1. Levels

Set in `.agenthub-config.yaml`, overridable per run with `--autonomy <level>`. Precedence: flag > config > `supervised`. A `--no-config` run is always `supervised`.

```yaml
workflow:
  autonomy: guided            # supervised | guided | autonomous  (default: supervised)
  stop-on: [migration, auth-security, secrets, tenant-isolation, environment-missing]   # autonomous only; this is the default
  batch-limit: 3              # positive integer | all  (default: 3; --batch only; see §5)
```

| Checkpoint | `supervised` | `guided` | `autonomous` |
|---|---|---|---|
| Step 1.5 trivial accept/escalate | ask | auto-accept (the researcher's `trivial` criteria are already mechanical) | auto-accept |
| Checkpoint 1 — story | ask | auto-approve if the §3 CP1 conditions hold, else ask | same, but only `stop-on` risks force a pause |
| Checkpoint 2 — brief | ask | auto-approve if the §3 CP2 conditions hold, else ask | same, but only `stop-on` risks force a pause |
| Validator `Important` findings | ask fix/accept | one automatic fix round; leftovers listed in the summary | same as guided |
| Checkpoint 3 — hand-off | summary, chain ends | same | same |
| Hard stops (§2) | n/a — human is already asked | **pause** | **pause** |

Checkpoint 3 never gates anything — the chain ends there at every level — so `autonomous` differs from `guided` in exactly one way: a risk trigger (§3) that makes `guided` ask is only logged under `autonomous`, unless it is in `stop-on`.

## 2. Hard stops — always a human, at every level

These pause `guided` and `autonomous` runs. Nothing auto-approves past them.

| # | Hard stop | Detected by |
|---|---|---|
| H1 | Config missing (candidate needs confirming) or invalid | Step 0 gate, unchanged |
| H2 | Open question in the researcher's §9 or the brief's "Risks and open questions" | Section non-empty and not `None` |
| H3 | Brief's file-level change plan names a path outside the resolved `backend`/`frontend`/`test` folders and files | Path-prefix comparison against `00-config-resolved.md` |
| H4 | Any loop limit in "Loop control" is exhausted (story/spec revisions, handoff, per-criterion test failures, validator Criticals) | Iteration events in `run-events.jsonl`; older `loop-state.jsonl` is read-only legacy input |
| H5 | An acceptance criterion is still `PARTIAL`, `FAIL`, or rests on an `UNENFORCED` gate after its retries (an environment-pending `PARTIAL` is handled like `PENDING`, below) | Mechanical AC roll-up rule, unchanged |
| H6 | Dirty working tree at the start of a batch | `git status --porcelain` non-empty |

The hub still never pushes or opens a PR at any level.

A criterion marked `PENDING` because an external environment is unavailable, or `PARTIAL` only because such a check is still pending, is not retried as if it failed, is not sent back to the builders, and does not block unrelated local checks. It remains pending through validation and prevents `PR_READY`; if a human explicitly accepts the gap, use `HANDOFF_WITH_ACCEPTED_GAPS` without changing the criterion outcome.

The UI gate (feature-factory Step 6) blocks `PR_READY` only in repos that set `ui-gate.command`; elsewhere it warns and records. A gate failure for missing evidence or a failed assertion is a validator Critical and loops back to the builder under the same limit (then H4). An auth or environment failure makes the `[UI]` criteria `PENDING` and does not loop. A saved login session that fails the UI preflight pauses the run at every level until the user re-runs the login command (only the user enters the code); with no re-login in the session the run ends `NOT_READY` and `RESUME.md` says how to resume. Handing off past the gate takes a named human `accepted_with_gaps` decision listing each `[UI]` criterion accepted unverified; nothing auto-approves it.

## 3. Auto-approval conditions

**Risk triggers** are a fixed vocabulary: `migration`, `new-dependency`, `auth-security`, `breaking-contract`, `tenant-isolation`, `secrets`, `environment-missing`, `money-movement`, `data-deletion`. `spec-writer` declares them in its `Risk triggers` line (agents/spec-writer.md); for Checkpoint 1 the orchestrator reads them off the researcher's §5 Risks categories (`migrations`, `tenant isolation`, `secrets`, `environment`, `money movement`, `data deletion`) and §3/§2 for a needed new dependency. `money-movement` means the change creates, alters, reverses or reconciles a payment, charge, refund, payout, balance or ledger entry; `data-deletion` means it removes or irreversibly overwrites stored user or tenant data (hard delete, purge, truncate, destructive backfill, retention job).

**Checkpoint 1 auto-approves when all hold:** `02-story.md` has at least one numbered AC; no H2; no risk trigger present (`guided`) / none in `stop-on` (`autonomous`).

**Checkpoint 2 auto-approves when all hold:** the `Risk triggers` line is present (absent → ask); no H2; no H3; every AC number in `02-story.md` is cited in the brief's "Tests required" (a missing citation is a revision round that counts against the 3-iteration limit, then H4); no risk trigger present (`guided`) / none in `stop-on` (`autonomous`).

When a condition fails the checkpoint behaves exactly as under `supervised`: show the artifact, call out the failing condition first, ask approve / request changes / reject.

## 3a. Risk tiers

Every run gets a `Tier: 0|1|2|3`, derived by `skills/feature-factory/derive-tier.py` from facts the orchestrator extracts with grep/count (the `Risk triggers` line, `Builders needed`, whether Data model and API changes are `None`, whether every file to change is prose, whether the story is `ready`). Tiers come from risk triggers and file content, not path globs, and no agent is asked to judge them. The tier is recorded as `tier: <n>` in `00-config-resolved.md`, in the `00-approvals.md` row, and in the Checkpoint 3 summary.

| Tier | Shape (before triggers) | Checkpoints at `guided`/`autonomous` |
|---|---|---|
| 0 | Documentation or planning prose only: no builder side, Data model and API `None`, every file to change is prose that no code, CI or build parses or executes, and **no** risk trigger is `yes`. Agent, skill, rule and `CLAUDE.md` files are instructions, not prose, so they are never Tier 0 | None. Step 1.5 sets the tier and skips the story and brief |
| 1 | One builder side, Data model and API `None`, none of `new-dependency`, `breaking-contract`, `environment-missing`, and the input story is already `ready` (from `llm-context/stories`) | Checkpoint 1 follows the normal autonomy rules (the tier is derived only after the brief exists); Checkpoint 2 auto-approves because the story is `ready` and its mechanical conditions hold (H2, H3, AC citation, `Risk triggers` line present) |
| 2 | Any other code or config change | One checkpoint, the brief: it auto-approves under the same mechanical conditions |
| 3 | Any of `migration`, `auth-security`, `tenant-isolation`, `money-movement`, `data-deletion`, `secrets`, or a Data model change | Checkpoints 1 and 2 both ask a human, at every autonomy level and regardless of `stop-on` |

A trigger raises any shape tier to Tier 3; a Tier 2 shape with a trigger is handled as Tier 3 (`fell_through` in the script's output). A missing or incomplete `Risk triggers` line derives Tier 3. `new-dependency`, `breaking-contract` and `environment-missing` do not by themselves force Tier 3 handling, so under a derived Tier 1 or 2 they no longer make `guided` ask, but they still pause `autonomous` when listed in `stop-on`, and `stop-on` always applies on top of the tier. Hard stops H1 to H6 apply at every tier, Tier 0 included.

At `supervised` the tier is derived and recorded but every checkpoint still asks. Tier-based relaxation needs `guided` or `autonomous`.

**Merging is outside the hub.** The hub never pushes or opens a PR, so the Tier 0 "merge without a human approval step" rule lives in the PR skills (`pr-create` records the tier in the PR body, `pr-merge` and `product-flow` route by it). Tier 0 merging unattended also needs GitHub auto-merge enabled and lint and CI set as required checks on the target repository; without them a Tier 0 PR waits or merges unchecked. Until the repository owner has enabled both, treat Tier 0 merges as needing explicit approval.

## 4. Audit trail

Auto-approval is only safe if it is reviewable afterwards.

- `02-story.md` / `03-spec.md` get `STATUS: AUTO-APPROVED (autonomy=<level>)` instead of `STATUS: APPROVED`. Everything downstream treats either marker as "approved".
- `00-approvals.md` gets one row per decision, appended the moment it is made: `| checkpoint | decision (HUMAN-APPROVED / AUTO-APPROVED / HARD-STOP) | autonomy | conditions checked | risk triggers present | tier |` (tier is `-` before it is derived).
- The Checkpoint 3 summary opens with an "Auto-approved decisions" section built from that file, so one read shows everything a human did not see.

## 5. Batch mode — one approval for a roadmap

```
/feature-factory --batch <roadmap.md> [--autonomy guided|autonomous] [--limit N]
```

Requires `guided` or `autonomous` (a `supervised` batch would just be N supervised runs; the skill asks you to pick a level instead).

1. **Parse.** Each top-level bullet or `##` heading in the roadmap is one feature, in order. An optional `depends-on: <number>` line marks a prerequisite. The orchestrator writes `<project>/.claude/feature-factory/_batch/<batch-slug>/batch.md`: an ordered table of `# | feature | slug | status` where status is `pending | running | done | stopped | skipped | blocked`.
2. **Brief the segment, then one checkpoint.** Up to 3 stories are researched and briefed before the first build, and approved from one list (see the skill's "Segment approval"). `segment-approval.py` records each approval; a story re-stops only if its brief changes materially.
3. **Run sequentially**, not in parallel — features share the working tree. Each feature runs the full chain under the chosen level, with its own state directory and its own `run-feedback` scorecard.
4. **Git.** Work happens on a local branch `batch/<batch-slug>`, with one local commit per completed feature (so each feature's diff is isolated and revertable). Nothing is pushed.
5. **Segment limit (`--limit N`, or `workflow.batch-limit`; default 3).** Precedence: `--limit` flag > `workflow.batch-limit` > 3. A long roadmap in one conversation fills the context window, and quality drops well before it is full. After `N` features reach `done` in one invocation, the orchestrator stops cleanly at the feature boundary (tree clean, commit made, `batch.md` updated) and writes `_batch/<batch-slug>/RESUME.md` with the exact command to continue. Only features completed in *this* invocation count; previously `done`, `skipped`, and `blocked` features do not. `--limit all` (or `0`) removes the cap. Choose `N` from your context window: 3 is a conservative default, 5 is reasonable on a 1M-token window with small features, and 1 gives one feature per session. The limit is a normal stop, not a hard stop; it never skips or shortens a checkpoint.
6. **`carry-forward.md`.** After each feature's commit the orchestrator appends short bullets to `_batch/<batch-slug>/carry-forward.md`: decisions, exported names, response shapes, and accepted gaps that later features rely on. A resumed invocation reads it, so a fresh session loses nothing that a hand-off would have carried. Keep it factual and terse; it is not a transcript.
7. **Hard stop mid-batch.** The batch pauses at that feature (`stopped`) and asks: resume after you fix it, skip it (its dependents become `blocked`), or abort. It never silently continues past a stopped feature.
8. **One combined hand-off** when no feature is `pending`, instead of N Checkpoint 3 summaries: a per-feature table (status, files, tests, open validator findings, risk triggers seen), the combined "Auto-approved decisions" section across all segments, and each feature's scorecard line. A segment stop prints only the `RESUME.md` summary.
9. **Resume.** Re-running with the same roadmap reads `batch.md` and skips `done` features; start it in a fresh session so each segment begins with an empty context. `RESUME.md`, `batch.md`, and `carry-forward.md` live under `.claude/feature-factory/`, which is gitignored in consuming projects, so they never dirty the tree (the dirty-tree check H6 applies on every invocation).

## 6. Tuning

`run-feedback`/the drift signals record when an auto-approved feature later hit a validator Critical or a hard stop. Repeated cases mean the trigger heuristics are too loose: tighten them in `agents/spec-writer.md` (the `Risk triggers` definitions) or move the level back to `supervised` for that project.
