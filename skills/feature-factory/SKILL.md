---
name: feature-factory
version: 1.18.0
hub-source: agent-hub
description: Orchestrates the 7-agent factory chain to build a feature from idea to validated implementation, with three human checkpoints that a configurable autonomy level (`supervised`/`guided`/`autonomous`) can auto-approve when mechanical conditions hold, a batch mode that runs a roadmap on one approval in resumable segments of `--limit N` features (default 3, set per project with `workflow.batch-limit`), a blocking config gate, an environment preflight, mechanical gate/AC enforcement, a trivial-tier fast path for small features, and an automatic mechanical run-feedback scorecard at hand-off.
---

# Feature Factory

Orchestrates the 7-agent factory chain: researcher → story-writer → spec-writer → backend-builder + frontend-builder → test-verifier → validator.

Three human checkpoints — story approval, brief approval, PR review — for `standard`-tier features. A `trivial`-tier feature (see [Step 1.5](#step-15--complexity-tier)) collapses the first two into one lightweight checkpoint and skips story-writer and spec-writer entirely; test-verifier and validator still run unchanged. Everything else runs on its own. How many of those checkpoints actually wait for a human is set by the [autonomy level](#autonomy-levels); `/feature-factory --batch <roadmap> [--limit N]` runs many features on one approval, stopping cleanly every N features (`workflow.batch-limit`, default 3) so each segment starts with a fresh context window — see [Batch mode](#batch-mode). The backend/frontend step runs sequentially or in parallel per feature — see [Step 4](#step-4--build) and [graph-engine](../graph-engine/SKILL.md).

## When to use

The user invoked `/feature-factory <feature description>` (or asked to "build feature X with the factory") and wants to build a feature end-to-end through the chain.

**Do not use this skill for:**
- One-line bug fixes (overkill — use direct edits)
- Pure refactors with no user-visible behaviour change
- Exploratory work where the goal isn't yet a concrete feature

## The chain

### Run event capture

For every run, append events to `run-events.jsonl` using the [Run Event Contract](../loop-engine/run-event-contract.md). On a fresh run, emit `run_started` with `history_coverage: complete` and start the `config` stage before reading the config; on resume, append `run_resumed` with `complete` only if the existing event history covers the whole run, otherwise `forward_only`. Append `stage_started` immediately before each stage begins and `stage_completed` as soon as it ends; for an ineligible or fast-pathed stage, record `SKIPPED` and its reason without inventing a start. Stage IDs are `run`, `config`, `preflight`, `research`, `complexity`, `story`, `spec`, `build`, `test-verification`, `validation`, `feedback`, and `handoff`; `run` labels run-level events and has no start/completion of its own. `batch-control` is used only in the batch log (see [Batch mode](#batch-mode)).

Record each actual agent invocation with `agent_started` / `agent_completed` and a unique `invocation_id` (including each parallel builder and retry). Before showing a checkpoint that waits for the user, append `checkpoint_wait_started`; immediately after the response, append `checkpoint_resolved`. Auto-approval records `auto_approved` without a wait event. A request for changes resolves that checkpoint attempt as `changes_requested`; the later approval is a separate resolution. Record loop phases and iterations per the loop-engine contract, not as ad-hoc phase/result strings. Wrap each verification pass in `verification_started`, appended before the pass's first gate or agent starts, and `verification_completed` when it returns, sharing a `verification_id` unique within the run (for example `test-verification-1`, `validation-2`). A Step 5 pass is the orchestrator-owned gates plus test-verifier; a Step 6 pass is one validator run, plus the gate re-run before it after a loop-back. Each re-run after a builder loop-back is a new pass with a new ID.

After Step 0 has resolved configuration and Step 1.5 has resolved the tier, append `run_metadata_recorded` with project shape, tier, and `one_off` or `batch` execution mode. At Step 5, record the test-verifier's criterion outcomes and evidence references; at Step 6, append the final validation snapshot and make `07-validator.md` reflect it. Immediately after the final validation snapshot (which includes the UI gate result when the gate ran; see Step 6), append `handoff_prepared` (with `stage: validation`, before validation's `stage_completed`) carrying the final disposition and `final_verification_seq`; this marks the time-to-PR-ready boundary before the scorecard runs. Step 7 then records the `feedback` stage and invokes run-feedback, followed by the `handoff` stage. Append `run_completed` after the summary is presented, pointing to the same validation event (or `null` if verification never ran). Do not emit a completion event while a stage, agent invocation, or human wait remains active.

Events describe transitions that just happened. Never reconstruct a timeline from artifact presence or write events retroactively. On resume, read existing events first; if only legacy files exist, preserve them and start a `forward_only` event history as described in the contract.

### Agent launch contract and monitoring

Real defect: a `spec-writer` launched with `model: opus` ran 56 minutes at `xhigh` effort and was stopped by the user having written nothing; the same job later finished in about 1 minute on Sonnet. The model had been chosen per call, the call outranks the agent file's `model:` and `effort:` (they are only defaults), and nothing watched the run. Budgets, the incident numbers and the stop/resume procedure are in [docs/agent-budget-guide.md](../../docs/agent-budget-guide.md).

**Before every agent spawn** (each agent in the chain, each parallel builder, each retry), append one row to `00-agent-launches.md` in the state directory: agent, invocation id, model, effort, justification (or `default`), time budget, first-artifact target, output path, and trusted inputs. Then:

- **Pass no `model` and no `effort`** on the Agent call, so the agent file's frontmatter applies. Override only with a justification from the closed list `architecture | security | recovery-after-failure`, written into that row. A first attempt is never `recovery-after-failure`. Opus or an effort above `medium` also gets the tighter budget in the guide, and gets a narrow, timeboxed question rather than the whole deliverable (Sonnet drafts; Opus reviews one decision).
- **State only what the next checkpoint approves.** Never ask an agent to re-verify an input wholesale; `01-research.md` and the approved story are trusted inputs, with at most 5 spot-checks of low-confidence claims.
- **Run in the background** (`run_in_background: true`) any agent that can take more than a few minutes, so it can be monitored and stopped.
- To override, put the tag in the Agent call's `description`, for example `Review the D1 state machine [override: architecture]`, and pass `model`/`effort`. The hub's launch-gate hook (`hooks/agent-launch-gate.py`, when installed) strips `model`/`effort` from any call without a valid tag and logs it to `.claude/agent-gate.log`; the rules above apply regardless of the hook.

**While an agent runs, do not just wait for the completion notification.** Check progress every 1 to 2 minutes (`python3 <hub>/hooks/agent-watch.py --agent <id>` or the newest-run default, which exits 2 on a stall or an exceeded budget; otherwise read the agent's transcript tail for the time of the last response and whether the output file exists). Escalate:

| Trigger | Action |
|---|---|
| An API request with no response for 3 minutes | Stall. Tell the user the agent, model, effort and elapsed time; `TaskStop` it, then relaunch on the default model with the saved draft (a nudge cannot reach a request that is itself stalled) |
| 50% / 80% of the time budget | Heartbeat line, then a warning to the user |
| Budget reached, or `maxTurns` reached | `TaskStop` (or take the partial return), salvage the output file, resume with `SendMessage` using "finish the draft now, list gaps as OPEN questions", or relaunch narrower |
| 2x budget, or no artifact at all | Record a short postmortem note in `00-agent-launches.md` |

A timeout with a partial artifact is a normal, recoverable outcome: resume from the saved file; do not restart from zero. `SendMessage` to a running background agent is delivered at its next tool round, so use it to say "write now"; use `TaskStop` for a stall.

### Step 0 — Config gate (blocking)

**This is a gate, not a lookup. Nothing downstream runs until it resolves.** The chain does not proceed on assumed defaults — a wrong assumption here is paid for four times over, once by every agent that has to re-derive what the config should have told it.

Read `<project>/.agenthub-config.yaml`. Exactly one of three outcomes:

#### Outcome A — missing

Do **not** assume `full-stack`, and do **not** just tell the user to go make a file. Generate a candidate and ask them to confirm it:

1. Run the hub's detector: `<hub>/agent-hub-detect.sh -d <project>` (dry-run — prints YAML to stdout, writes nothing).
2. Show the user the proposed YAML in full.
3. **🛑 Ask: accept / edit / abort.**
   - *accept* → write it to `<project>/.agenthub-config.yaml`, then continue to validation below.
   - *edit* → take their changes, show the result, ask again.
   - *abort* → stop the chain. Do not fall back to defaults.

If the detector is unavailable (hub path unknown, script missing), hand-write a candidate from what's actually in the repo — read `package.json` / `pyproject.toml` / `go.mod`, list the real folders, quote the real scripts — and still require explicit confirmation. Never invent a command you haven't seen in a manifest.

#### Outcome B — present but invalid

**Fail. Do not proceed.** A config that names things which don't exist is worse than no config, because every downstream agent will trust it and report green against commands that never ran. Validate all of the following and report *every* failure at once, each with the offending key and value:

| Check | Fails when |
|---|---|
| Folders exist | any path in `backend.folders`, `frontend.folders`, or `test.folders` is not a directory |
| Files exist | any path in the optional `backend.files` / `frontend.files` is not a file |
| Commands resolve | any `test-command`, `typecheck-command`, `lint-command`, `test.command`, `test.fast-command`, or `test.slow-command` names a script/binary that doesn't exist (check `package.json` scripts, `pyproject.toml`, or `$PATH`) |
| Test tiers are paired | exactly one of `test.fast-command` / `test.slow-command` is set |
| **Folders don't overlap** | any `backend.folders` entry is inside a `frontend.folders` entry, or vice versa |
| Files respect the other side's folders | a `frontend.files` entry sits inside a `backend.folders` entry, or vice versa |
| Shape is known | `project.shape` is not one of `full-stack` \| `backend-only` \| `frontend-only` \| `library` |
| Shape matches sections | shape is `backend-only`/`library` but `frontend.folders` is populated, or `frontend-only` but `backend.folders` is populated |
| Parallel flag is known | `build.parallel-builders` is set and is not `auto` \| `always` \| `never` |
| Autonomy is known | `workflow.autonomy` is set and is not `supervised` \| `guided` \| `autonomous`, or `workflow.stop-on` contains anything outside the risk-trigger vocabulary in [docs/autonomy-guide.md](../../docs/autonomy-guide.md#3-auto-approval-conditions) |
| Batch limit is known | `workflow.batch-limit` is set and is not a positive integer or `all` |
| UI gate is well-formed | `ui-gate` is set but `command` or `roles` is empty, `trigger-paths`/`exclude-paths` is not a list, or a role's route does not start with `/` |

`ui-gate.*` commands are exempt from "Commands resolve": a repo opts in before its gate scripts exist, and a missing script fails closed at the gate (Step 6), not here.

If `test.command` (or any configured `*-command` key) resolves to a placeholder rather than a real command — `agent-hub-detect.sh`'s own fallback text (`echo 'no test command configured'`), or a `REPLACE_ME` folder it couldn't confirm — treat that the same as failing the "commands resolve" check: **fail, do not proceed.** Point the user at the `test-bootstrap` skill to install a real framework and smoke test first, then re-run Step 0. A chain that "passes" tests by running `echo` is worse than one that visibly has no tests, because the coverage report and validator will both report green.

The overlap check matters more than it looks. `backend.folders` is a **hard scope restriction** for backend-builder, and the same is true of `frontend.folders` for frontend-builder. If `frontend.folders` contains `src/app` while `backend.folders` contains `src/app/api`, then frontend-builder is authorised to rewrite your API routes. Narrow one side; don't let both claim the same tree.

**When a framework directory genuinely holds both halves** — Next.js App Router being the common case, where `src/app` contains `api/` routes *and* `page.tsx`/`layout.tsx` — don't hand the whole folder to one builder. Give the shared folder's subtree to the backend and list the frontend's individual files under the optional `frontend.files` key (or vice versa):

```yaml
backend:
  folders: [src/app/api, src/lib]
frontend:
  folders: [src/components, public]
  files: [src/app/page.tsx, src/app/layout.tsx, src/app/globals.css]
```

`backend.files` / `frontend.files` are optional and behave as an extension of that side's `folders` for scope purposes.

Offer to re-run detection (`--force`) or let the user fix the file by hand, then re-validate. Nothing proceeds on an invalid config.

#### Outcome C — present and valid

Proceed — and **make the gate binding** (see below).

#### Binding the resolved config

Write the resolved values to `<project>/.claude/feature-factory/<feature-slug>/00-config-resolved.md`:

```markdown
# Resolved config — <feature-slug>
Source: <project>/.agenthub-config.yaml (validated <ISO-8601 timestamp>)
Origin: existing | generated-and-confirmed-this-run

shape: full-stack
builders eligible: backend-builder, frontend-builder
backend.folders: src/app/api, src/lib
frontend.folders: src/components, public
frontend.files: src/app/page.tsx, src/app/layout.tsx
test.command: pnpm test
test.fast-command: pnpm test:fast       # optional; configure with test.slow-command as a pair
test.slow-command: pnpm test:slow
backend.test-command: pnpm test
backend.typecheck-command: pnpm exec tsc --noEmit
backend.lint-command: pnpm lint
build.parallel-builders: auto
autonomy: guided            # resolved: --autonomy flag > workflow.autonomy > supervised
stop-on: migration, auth-security, secrets, tenant-isolation, environment-missing
batch-limit: 3              # resolved: --limit flag > workflow.batch-limit > 3 (batch mode only)
ui-gate: warn-only          # enforced when ui-gate.command is set; then also list every ui-gate.* key
```

**Every downstream agent reads this file, not the YAML.** That is what makes Step 0 binding rather than advisory. It also means each command string is resolved and validated exactly once instead of being re-derived by the researcher, the spec-writer, and both builders. Always record `test.command` and both tier fields; write `not configured` for the fast/slow pair when absent. If configured, the pair must exist together and `test.command` must select the full suite. See [test tiering](../../docs/test-tiering-guide.md) for selection and reporting rules.

This is a real bug the hub has shipped: a project correctly declaring `shape: backend-only` still had frontend-builder spawned on 8 of 18 features, each time to write a one-line "N/A — backend-only" placeholder. Step 0's decision was being recomputed, and ignored, downstream.

#### Shape → chain

| `project.shape` | Chain adjustment |
|---|---|
| `full-stack` | All 7 agents eligible. |
| `backend-only` | frontend-builder **never spawns**. test-verifier exercises API or CLI only. |
| `frontend-only` | backend-builder **never spawns**. The spec must say where the API lives (external service, mock). |
| `library` | Same as `backend-only`. spec-writer treats the package's public surface as the "API". |

"Never spawns" is literal. An ineligible builder is not spawned to report its own inapplicability — the orchestrator writes the placeholder itself (see Step 4).

**Per-feature override.** Even when `project.shape` allows both builders, **skip a builder when the spec-writer's brief has no work for it.** The brief is the per-feature source of truth — a `full-stack` project can still run a 6-agent chain for an API-only feature. The skip rule:

- Backend-builder skipped if the brief's `API changes` and `Data model changes` sections are empty or marked `None`.
- Frontend-builder skipped if the brief's `Frontend changes` section is empty or marked `None`.

#### Escape hatch

`/feature-factory --no-config <description>` runs without a config for a genuine one-off. It assumes `full-stack`, always runs at `supervised` autonomy, and the Checkpoint 3 summary must state prominently that the run was unconfigured and which commands were guessed. Use it for throwaway experiments, not for real features.

### Step 0.5 — Environment preflight

The orchestrator runs this itself, before spawning `researcher` — `researcher` has no Bash access and cannot probe tool availability. Real defect this closes: Docker Desktop's absence blocked the same acceptance criterion across backend, frontend, *and* validator rounds of one run, discovered only mid-build each time, because nothing checked for it before research began.

Probe for whatever the feature is plausibly going to need, based on `00-config-resolved.md`'s stack and the feature description — not an exhaustive tool inventory:

- A container runtime, if the project's config or manifest references one (`docker --version`, or check the daemon is actually reachable, not just that the CLI exists on `$PATH`)
- A DB client matching the project's declared database, if migrations or seed data are plausible for this feature
- A deploy/preview CLI matching the project's declared platform (e.g. `wrangler`, `vercel`, `flyctl`) if the feature or its acceptance criteria are likely to need a preview/deploy step

- The agent guardrail hooks. They fail open by design, so run the check that makes a silent failure loud: `python3 ~/.claude/hooks/agent-hooks-check.py --project <project root>` (add `--hub <hub path>` when the hub checkout is known). It verifies that the scripts exist, match their manifest (and the hub copy, when given), are wired in a settings file, run (python3 present, a synthetic payload behaves), and have logged no recent fail-open errors. If it exits 1, or the script itself is missing (hooks not installed), put its output in the preflight block under a prominent warning: model/effort overrides are not being stripped, spec-writer is not confined to its draft path, and stalls are caught only if you run `agent-watch.py` yourself. Do not block the run; tell the user how to fix it (re-copy `hooks/`, wire per [docs/agent-budget-guide.md](../../docs/agent-budget-guide.md)). Record the result in `00-preflight.md`.
- The session's permission mode (the `permission_mode` shown in hook input or session context; if you cannot tell, ask the user once). Claude Code protects `.claude/`, and a background subagent can write its draft under `.claude/feature-factory/` only in `auto` mode. In any other mode, warn the user in the preflight block: "spec-writer cannot save its draft under `.claude/` in `<mode>` mode; it will return the brief and I will save `03-spec.md` myself, so a manual interrupt will lose its output." Do not block on it; consider switching to `auto` for the spec stage.

Record the result — present/absent, and version if present — as one short block, and pass it as an input to `researcher` alongside the feature description. Do not block Step 1 on a missing tool; the point is to surface it as a Risk early, not to gate research on infrastructure being installed. If something needed turns out missing, `researcher` folds it into Risks (§5, `environment` category) per `agents/researcher.md`'s "Environment preflight" section, and the checkpoint at Step 2 or Step 1.5 is where the user decides whether to install it now or accept the risk and proceed.

### Asking the owner: one batch, never serial

A checkpoint never asks one question, waits, then asks the next. Before asking anything, collect every open decision for the story (or, in batch mode, for the whole batch checkpoint) and ask them once:

1. **Read the decision log first.** If `llm-context/decisions.md` exists, check each candidate question against it. A question an entry answers is not asked: apply the entry and cite its ID (`D-nn`) in the artifact and in the `00-approvals.md` row. Never re-ask a settled question.
2. **Collect.** Gather the researcher's §9 open questions, the story's open questions, the brief's "Risks and open questions", and any gap or fix/accept choice the checkpoint itself raises (for example validator `Important` findings). Drop duplicates.
3. **One numbered list.** Each item is `Q<n>: <question> | Recommend: <answer> | If wrong: <one-line failure mode>`. The agents already write their open questions in this form; the orchestrator adds a recommendation and failure mode to any item that lacks one. An item with no recommendation is a defect in the list, not a reason to ask without one.
4. **One reply.** Show the artifact and the list together and ask the owner to answer by number (`Q1 ok, Q2 use X`). "Approve" with no further text accepts every recommendation. Record the answers in the artifact, and append each new owner decision to `llm-context/decisions.md` with the date when that file exists.

Open questions are still hard stop H2 at `guided` and `autonomous`: the batch is what the human is asked, not a way to skip the stop.

### Step 1 — Research
Spawn the `researcher` agent. Inputs: the feature description + project CLAUDE.md + Step 0.5's preflight result.
Save the output to `<project>/.claude/feature-factory/<feature-slug>/01-research.md`.
Do not show the user — the next checkpoint is more useful to review.

Any library the researcher names as a recommendation carries a peer-dependency check against the project's real manifest (see `agents/researcher.md`'s "Peer-dependency verification") — a conflict discovered this early is one research pass; discovered by a builder mid-build, it's the three-round-trip defect this closes.

### Step 1.5 — Complexity tier

The researcher is the first agent with real evidence about scope — it has read the actual files, so this is where the tier gets decided, not as a blind heuristic against the raw feature description before anything was read. Read `01-research.md`'s "Suggested complexity tier" field.

**🛑 CHECKPOINT (trivial fast-path only) — if the researcher suggests `trivial`, show the user its one-paragraph scope read and the file it names. Ask: accept fast path, or escalate to standard?** At `guided`/`autonomous` autonomy, accept automatically (the `trivial` criteria are already mechanical) and log it — see [Autonomy levels](#autonomy-levels).

- *Escalate*: proceed to Step 2 (Story) as normal — the standard chain, unchanged.
- *Accept*: mark `<feature-slug>` as `tier: trivial` in `00-config-resolved.md` (append, don't overwrite the config gate's own fields) and skip directly to Step 4 (Build). Story-writer and spec-writer do not run.

If the researcher suggests `standard`, skip this checkpoint entirely and proceed straight to Step 2 — a `standard` suggestion needs no separate confirmation, since the full two-checkpoint chain is already the safe default.

**Tier 0 (documentation or planning prose only).** Independently of the `trivial` suggestion, at `guided`/`autonomous` the orchestrator checks for Tier 0: every file the researcher's §2 says must change is prose (documentation or planning text that no code, CI or build parses or executes; agent, skill, rule and `CLAUDE.md` files are instructions, so they are not prose), no builder side applies, and the researcher's §5 Risks name none of tenant isolation, secrets, migrations, money movement, data deletion or environment. Judge by the file's content, not its path. When all hold, run `python3 <hub>/skills/feature-factory/derive-tier.py --risk-line "<a Risk triggers line built from §5, all no>" --prose-only yes` and, if it prints `tier` 0, append `tier: 0` to `00-config-resolved.md`, log an `AUTO-APPROVED` row (tier 0) in `00-approvals.md`, skip Steps 2 and 3, and run Steps 4 to 7 as in the trivial tier below, with one builder for all the listed files. There is no approval step for the run. At `supervised` the tier is recorded and the usual checkpoint asks. See [docs/autonomy-guide.md §3a](../../docs/autonomy-guide.md#3a-risk-tiers), including the repository prerequisites for unattended Tier 0 merges.

**Why one checkpoint, not zero (at `supervised`).** This skill's own "What this skill does NOT do" section treats the pre-build gate as non-negotiable at the default level. A trivial-tier run does not violate that: it still gates on human approval before any code changes, it just consolidates the two pre-build checkpoints (story approval, brief approval) into one, because for a single-file, no-data-model, no-new-dependency change there is nothing in a separately-approved story or brief that the researcher's scope read didn't already establish. Checkpoint 3 (PR review) is untouched either way.

**What "trivial" skips and what it doesn't.** Story-writer and spec-writer (and their prose) are skipped. Everything downstream of Step 4 — test-verifier's negative-control requirement and mechanical AC roll-up rule, validator's Critical-finding gates, the loop-control limits — runs exactly as it does for a `standard` feature. See "Trivial tier and the build/verify chain" below for how a builder without a brief still gets the inputs those agents expect.

### Step 2 — Story
Spawn the `story-writer` agent. Inputs: feature description + researcher's output.
Save to `02-story.md`.

**🛑 CHECKPOINT 1 — Show the user the user story and acceptance criteria, with the story's open questions as one [batch](#asking-the-owner-one-batch-never-serial). Ask: approve, request changes, or reject?**

- Rejected: stop. Ask what to do next.
- Request changes: capture the specific feedback, re-spawn story-writer with it, save as a new version, return to checkpoint.
- Approved: add `STATUS: APPROVED` marker to `02-story.md` and proceed.

**Autonomy:** at `guided`/`autonomous`, evaluate the Checkpoint 1 conditions in [docs/autonomy-guide.md §3](../../docs/autonomy-guide.md#3-auto-approval-conditions). All hold → mark `STATUS: AUTO-APPROVED (autonomy=<level>)`, append a row to `00-approvals.md`, proceed without showing the story. Any fails → run the checkpoint as above, naming the failed condition first.

### Step 3 — Spec
Spawn the `spec-writer` agent under the [launch contract](#agent-launch-contract-and-monitoring). Inputs: approved story + researcher's output + project CLAUDE.md, and the absolute path of `03-spec.md` in the state directory. The spec-writer writes its draft to that file itself (skeleton first, then refined in place) and also returns the brief. If the agent could not write the file (a refused Write, as in any non-`auto` mode, or standalone use), the fallback is explicit: take the brief from the agent's final message, save it as `03-spec.md` yourself with `STATUS: DRAFT` on the first line, and carry on to Checkpoint 2. A `03-spec.md` still marked `STATUS: DRAFT` after the agent stops is a partial brief: resume the agent with `SendMessage` or relaunch it with the draft, and never show it at Checkpoint 2 as final. Treat `01-research.md` as trusted input; do not instruct the agent to re-verify it.

**Derive the tier.** With the brief saved, extract the facts mechanically (the `Risk triggers` line; `Builders needed`; whether Data model changes and API changes are `None`; whether every file in the change plan is prose; whether the input story's status is `ready`) and run `python3 <hub>/skills/feature-factory/derive-tier.py --risk-line "<the line>" --backend yes|no --frontend yes|no --data-model yes|no --api yes|no --prose-only yes|no --story-ready yes|no`. Append `Tier: <n>` as a line after `Risk triggers:` in `03-spec.md` (the spec-writer never writes it), add `tier: <n>` to `00-config-resolved.md`, and put it in the `00-approvals.md` rows and the Checkpoint 3 summary. A missing `Risk triggers` line derives Tier 3. The derivation is a table (autonomy guide §3a), not a judgement: never ask an agent which tier applies.

**🛑 CHECKPOINT 2 — Show the user the technical brief, with its open questions as one [batch](#asking-the-owner-one-batch-never-serial). Ask: approve, request changes, or reject?**

This is the most important checkpoint. Watch for and call out:
- "store IDs in memory" or other anti-patterns the researcher flagged
- Missing tenant isolation
- Scope creep beyond the story
- API shapes that won't fit the UI

- Rejected: stop. Ask whether to revise the story (back to Step 2) or abandon.
- Request changes: capture the specific issue, re-spawn spec-writer, save as a new version, return to checkpoint.
- Approved: mark `STATUS: APPROVED` and proceed.

**Autonomy:** same pattern with the Checkpoint 2 conditions. The orchestrator itself runs the H3 path-prefix check, the AC-citation grep, and reads spec-writer's `Risk triggers` line — it does not ask an agent whether the brief is safe. Auto-approved → `STATUS: AUTO-APPROVED (autonomy=<level>)` plus an `00-approvals.md` row. At `guided`/`autonomous` the tier changes which `Risk triggers` block auto-approval: Tier 3 always asks (at every level, regardless of `stop-on`); under Tier 1 and 2 only the Tier 3 triggers block it, and `stop-on` still applies on top. A Tier 1 brief auto-approves because the story is `ready` and the mechanical conditions hold; a Tier 2 brief is the run's one checkpoint. At `supervised` the tier is recorded and the checkpoint asks.

### Trivial tier and the build/verify chain

A trivial-tier run has no `02-story.md` or `03-spec.md` when it reaches Step 4. Everything downstream that normally reads "approved story" or "approved brief" instead reads the researcher's scope read plus the single named file:

- **Step 4 (builder inputs)**: the researcher's output stands in for the brief. Since a trivial feature is single-file with no API/data-model change by definition (or it wouldn't have qualified), there is no contract to hand a second builder — Step 4 runs exactly one builder (whichever side owns the named file), never both.
- **Step 5 (test-verifier)**: give it the original feature description + researcher's output + the builder's summary in place of "approved story + approved brief." It maps each behavior to a testable statement (derived from the feature description, since there's no numbered AC list), adds only missing acceptance tests, and still runs the full negative-control requirement and mechanical AC roll-up rule from `agents/test-verifier.md` — unchanged. A trivial tier is a scope reduction, not a rigor reduction. With no brief there is no gate-owner plan, so a trivial run has no orchestrator-owned gates and no `06-orchestrator-evidence.md`: test-verifier owns every gate it relies on and lists each in its gate-enforceability report, and a gate it cannot run itself is `UNENFORCED`, never assumed.
- **Step 6 (validator)**: same substitution — feature description + researcher's output stand in for story + brief. All of validator's checks, including the negative-control confirmation and the production-reachability grep, run unchanged.
- **Step 7 (hand-off)**: the Checkpoint 3 summary states plainly that this feature ran the trivial fast path and names the file(s) touched, so the user reviewing the PR knows a story/brief was never produced.

### Escalation — trivial turns out not to be trivial

If backend-builder or frontend-builder discovers mid-run that the feature needs a migration, touches materially more than the one file the researcher named, or requires a new dependency, it must stop and report the discovery rather than proceeding on the wrong tier. The orchestrator then:

1. Marks the state directory `tier: standard (escalated from trivial)` in `00-config-resolved.md`.
2. Spawns `story-writer` and `spec-writer` **retroactively** — inputs are the original feature description, the researcher's output, *and* whatever the builder already learned (the specific files touched, the schema/dependency it discovered it needed). This is generated from what's already been learned, not from scratch: the story-writer and spec-writer prompts include the builder's partial-progress report so the story and brief reflect the real scope on the first draft, instead of re-deriving it as if Step 4 had never run.
3. Runs Checkpoints 1 and 2 as normal on these retroactively-generated documents — the human still approves a real story and a real brief before the chain proceeds, same as any standard-tier run.
4. Resumes at Step 4 with the (now approved) brief. Any work the builder already completed that's still valid is kept; work that contradicts the approved brief is redone.

This is the same escape valve a wrong `API contract confidence: high` call gets in Step 4 — the chain doesn't punish a wrong tier guess, it costs one extra round trip to correct it.

### Step 4 — Build

Apply the skip rules from Step 0 first:

- If `project.shape` is `frontend-only`, skip 4a.
- If `project.shape` is `backend-only` or `library`, skip 4b.
- If the brief's backend sections are empty, skip 4a even when shape allows it.
- If the brief's frontend section is empty, skip 4b even when shape allows it.

If only one of 4a/4b runs, there is nothing to parallelize — run it alone and proceed to Step 5. The choice below only applies when both builders run.

**Decide sequential vs. parallel.** This follows the [graph-engine protocol](../graph-engine/SKILL.md) — see [docs/graph-guide.md](../../docs/graph-guide.md) for the reasoning. Read `build.parallel-builders` from `.agenthub-config.yaml` (`auto` | `always` | `never`; default `auto`) and the brief's `API contract confidence` line:

| `build.parallel-builders` | `API contract confidence` | Mode |
|---|---|---|
| `never` | (any) | Sequential |
| `auto` (default) | `high` | Parallel |
| `auto` (default) | `low` | Sequential |
| `always` | `high` | Parallel |
| `always` | `low` | Parallel, but warn the user that confidence is `low` before proceeding |

#### Sequential mode

Run **backend-builder first**, then frontend-builder.

Why backend first here: without a high-confidence contract, the safest source of truth for the frontend is the backend's *actual* implementation, not a brief that might drift once backend really builds it.

a) Spawn `backend-builder`. Inputs: approved brief + researcher's output + project CLAUDE.md.
   Save its summary to `04-backend-summary.md`.

b) Spawn `frontend-builder`. Inputs: approved brief + researcher's output + backend-builder's summary + project CLAUDE.md.
   Save its summary to `05-frontend-summary.md`.

If frontend-builder surfaces an API mismatch:
- Save its feedback to `05-frontend-feedback.md`
- Loop back to step 4a, passing the feedback to backend-builder
- After backend re-implements, re-run frontend-builder
- Max 3 round trips per feature; if not converged, pause and ask the user

#### Parallel mode

Both builders read the brief's **API changes** section as the contract — neither reads the other's output as input. This is a `parallel-fanout` edge per the graph-engine protocol: spawn both concurrently (as a Claude Code dynamic workflow's `parallel()` call when available, or as two sequential subagent calls with the same contract-only inputs when it isn't).

a) Spawn `backend-builder`. Inputs: approved brief (contract source) + researcher's output + project CLAUDE.md.
   Save its summary to `04-backend-summary.md`.

b) Spawn `frontend-builder`. Inputs: approved brief (contract source, **not** backend-builder's summary) + researcher's output + project CLAUDE.md.
   Save its summary to `05-frontend-summary.md`.

**Fan-in — contract-check gate**, once both finish: diff three things — what the brief's API section promised, what `04-backend-summary.md` actually shipped, and what `05-frontend-summary.md` assumed. Save the result to `04b-contract-check.md`.

- **Match**: proceed to Step 5.
- **Mismatch**: loop back to whichever builder drifted from the brief (usually backend, since frontend built to the brief verbatim by construction). Re-run the contract-check after the fix.
- Max 3 round trips per feature; if not converged, pause and ask the user — the brief's API section is likely the actual problem, not either builder's implementation. This is the same reality-anchor principle graph-engine requires: the contract-check compares against the brief's literal text, not one builder's opinion of the other's code.

When a builder is skipped, **the orchestrator writes the placeholder itself — it does not spawn the builder to write it.** Spawning an agent to report that it has nothing to do costs a full context window and returns no information the orchestrator didn't already have from `00-config-resolved.md` and the brief.

The placeholder is one line naming the rule that caused the skip, so downstream agents see an explicit absence rather than a missing file:

- `04-backend-summary.md`: *"SKIPPED — project.shape is frontend-only (00-config-resolved.md)"*
- `05-frontend-summary.md`: *"SKIPPED — brief marks Frontend changes: None (03-spec.md)"*

### Step 5 — Verify
Before spawning `test-verifier`, append `verification_started` for this pass (see [Run event capture](#run-event-capture)) and read the brief's gate-owner plan. Run every orchestrator-owned positive gate on the current tree and save sanitized results to `06-orchestrator-evidence.md`. Capture a negative control once per distinct gate/enforcement mechanism; on a builder loop-back, reuse it only if the gate and its harness are unchanged, otherwise rerun the narrow control. A gate with no captured control is `UNENFORCED`; if a control cannot be safely or meaningfully run, record that limitation rather than claiming it passed. Do not include secret values or raw secret-bearing output. After any builder loop-back in Step 5 or Step 6, append `verification_started` for the new pass, rerun the positive gates on the fixed tree, and append results to `06-orchestrator-evidence.md` as a new section labelled with the loop point and iteration, before re-running test-verifier or validator. Both agents read the latest section, so the evidence never describes a pre-fix tree.

Spawn `test-verifier`. Inputs: approved story + approved brief + both builder summaries + changed-file diff or file list + `06-orchestrator-evidence.md` when present + the previous verifier/validator coverage report on a fix re-run. For a trivial-tier run, use the feature description and researcher's output in place of the story and brief; the verifier still identifies existing-test impact from those inputs and owns every gate (see [Trivial tier and the build/verify chain](#trivial-tier-and-the-buildverify-chain)).
Its report (acceptance tests added or existing tests cited, per-criterion coverage verdicts, gate-enforceability results, test run output) is **not** saved to its own file — hold it in context and hand it to `validator` in Step 6, which folds it into `07-validator.md`. There is no `06-coverage.md`; see `agents/test-verifier.md`'s "Output contract" and `agents/validator.md`'s "Coverage report" for why the merge happened.

Every gate relied on for a `PASS` must have an explicit owner in the brief and a captured negative-control result: `test-verifier` records controls for its gates; the orchestrator records controls for its own gates in `06-orchestrator-evidence.md`. A gate with no control is `UNENFORCED`, not evidence. On a fix pass, the latest evidence section must contain current positive results and either the negative-control result or a reference to an earlier same-run control when the gate and harness are unchanged. When the verifier returns, append the pass's `verification_completed` event with one outcome per criterion and sanitized evidence references before starting Step 6. Its `report_ref` is `invocation:<invocation_id>` of that test-verifier invocation, because the report is held in context rather than saved (it reaches disk later, folded into `07-validator.md`'s Coverage report); each evidence item's `ref` points at the test `file:line` or the `06-orchestrator-evidence.md` section it rests on.

After tests are added or selected, run `test.fast-command` once per pass when the fast/slow pair is configured; run focused tests separately only when they are outside that command or needed to diagnose a failure. Run the narrowest relevant slow tests only when the brief or project test strategy maps changed behavior to them; if that mapping is uncertain, run the slow suite. Do not also run `test.command` unless a full-suite check is explicitly required. Without the paired tier commands, run `test.command` as currently configured and do not infer its coverage. A skipped slow suite is `NOT_RUN`, never `PASS`; a criterion that depends on that slow evidence stays open. See [test tiering](../../docs/test-tiering-guide.md).

For each criterion result:
- `PASS`: continue
- `PARTIAL`: treat like `FAIL` for loop-control purposes — the specific sub-check named in the rationale needs a real fix (a synthetic/reused/not-executed check made real, or an `UNENFORCED` gate proven to fail), not a re-run that just relabels the same evidence. **Exception — environment-pending `PARTIAL`:** when the only incomplete sub-check is an environment-dependent `pending` check (an unavailable external environment with a named check and owner, which no builder change can satisfy), do not send it back to the builders; carry it to validation exactly like `PENDING` below.
- `FAIL`: identify whether the failing behaviour is backend or frontend. Loop back to the appropriate builder with the specific failing criterion. Re-run test-verifier after the fix.
- `UNCOVERED`: flag for the validator to decide severity.
- `PENDING`: name the exact unavailable check and owner, do not retry it as if it had failed, and carry it to validation. Continue unrelated local checks; never report it as verified.
- `NOT_APPLICABLE`: retain the explicit reason in the criterion row.

Max 3 fix attempts per `FAIL` or builder-fixable `PARTIAL` criterion; an environment-pending criterion gets none. If still not PASS, pause and ask the user (likely the brief is wrong).

Record evidence source separately from outcome: `mock`, `local_infrastructure`, `platform_preview`, `live_integration`, `static_analysis`, or `manual_review`. If a required external environment is unavailable, record the named pending check and owner; mocks do not establish live or preview verification. A missing environment leaves the criterion `PENDING` or `PARTIAL`, not `PASS`. Never record credential or secret values.

#### UI validation (`[UI]` criteria)

Every UI setting comes from the `ui-gate` keys in `00-config-resolved.md` (schema in `CLAUDE.md`); nothing here is project-specific.

**Mode.** `enforced` when `ui-gate.command` is set: the repo has opted in and the gate blocks `PR_READY`. `warn-only` otherwise: when the trigger fires, record `UI gate: not configured` and the `[UI]` criteria in `ui-gate-result.md` and the Checkpoint 3 summary, then verify as before. Nothing below blocks a warn-only run.

**Trigger**, computed by the orchestrator, never judged by an agent. It fires when either holds:
- any acceptance-criterion line in `02-story.md` contains the literal tag `[UI]`; or
- `git diff --name-only <base-sha>` (working tree included) lists a path under `ui-gate.trigger-paths` that is not under `ui-gate.exclude-paths`. Exclude route handlers (for example `app/api/`); the story tag still catches real UI work.

`<base-sha>` is HEAD when the feature's run starts; record it in `00-preflight.md`. A trivial-tier run has no `02-story.md`, so only the diff trigger applies. If neither holds, skip the UI step and the gate.

**Builder step (enforced mode).** When the trigger fires, the builder that owns the UI change does this before test-verifier runs:
1. **Roles.** Use only the configured roles the `[UI]` criteria exercise: those named in a `[UI]` line or in the story's UI checks table. If none is named, use every configured role.
2. **Preflight.** For each of those roles, load its configured authenticated route with the saved session `<ui-gate.session-dir>/<role>.json`. If it redirects to login, **pause and ask the user to run `ui-gate.login-command` for that role.** Only the user enters the code; agents never receive, type, request, or relay it. With no re-login in this session, the `[UI]` criteria are `PENDING`, the run ends `NOT_READY`, and `RESUME.md` (the batch's, or the run directory's for a one-off run) says to re-run the login command and resume. Record the result in `00-preflight.md`.
3. **Environment.** Run `ui-gate.seed-command` (resets and seeds the test database; it must refuse a non-test host), then start `ui-gate.dev-server-command` in the background and stop it after the specs. The server counts as started only when it answers on the spec base URL before the spec runner's timeout; a port conflict or a server that exits early is a failed start. Stop it by its process group when the specs finish, including after a failure. If either fails, the `[UI]` criteria are `PENDING`, not a builder fix.
4. **Specs.** Write one Playwright spec per `[UI]` criterion and run each against that server.
5. **Evidence** in the run directory: the spec (`ui/AC<n>.spec.ts`), `screenshots/AC<n>.png`, and `ui-results.json` with one entry per criterion: `criterion`, `status`, `spec`, `screenshot`, `timestamp`, `commit_sha` (HEAD at the run), and `tree`, the hash of the tested working tree:
   ```bash
   tmp=$(mktemp -u) && cp "$(git rev-parse --git-path index)" "$tmp" && GIT_INDEX_FILE=$tmp git add -A && GIT_INDEX_FILE=$tmp git write-tree; rm -f "$tmp"
   ```
   Evidence is stale only when the tested tree changed: `git diff-tree -r --name-only <tree> <current tree>` lists a trigger path (minus exclusions). Committing the same tree, such as the feature's own batch commit, does not stale it.
6. **Only the spec run counts.** Static markup checks, unit tests, and code reading never satisfy a `[UI]` criterion, and the builder must not list them as UI verification. A `[UI]` criterion's outcome comes from its `ui-results.json` entry and the gate.

#### Mechanical AC roll-up rule

`PASS` on an acceptance criterion is a claim that every sub-check behind it actually ran and actually enforces something — this is checked mechanically, not by vibes. **A required sub-check that cites a gate reported `UNENFORCED` makes the criterion `PARTIAL`. A required sub-check whose evidence is self-labelled `synthetic`, `reused`, `not executed`, or `pending` makes it `PARTIAL` when other relevant checks passed, otherwise `PENDING` (the check is waiting on a named environment and owner) or `UNCOVERED` (it can't be tested with the available framework). None of these is ever `PASS`** — regardless of how many other sub-checks for that criterion are solid, and regardless of what label test-verifier's report or `07-validator.md` originally attached to it. This is the same rule `agents/test-verifier.md` and `agents/validator.md` apply. The orchestrator does not pass a `PARTIAL` or `PENDING` criterion through to Checkpoint 3 as if it were a `PASS`; it stays visible as open work until fixed or the user explicitly accepts it as a known gap.

### Step 6 — Validate

**UI gate (enforced mode, trigger fired).** In every Step 6 pass, after `verification_started` and before validator, run `<ui-gate.command> <run-dir>` from the target repo root. Write `ui-gate-result.md` in the run directory: exit code, timestamp, the `tree` checked, and the printed missing items. That file is the gate's own artifact; `08-feedback.md` only summarises it. Pass it to validator as orchestrator-owned gate evidence. By exit code:
- `0`: passed.
- `3`, or the script is missing or not executable: auth or environment failure. The affected `[UI]` criteria are `PENDING`, with no builder loop, and the run cannot be `PR_READY`. This is the fail-closed case for an opted-in repo whose gate script does not exist yet.
- any other non-zero (missing evidence or a failed assertion): a Critical finding against the named criteria. Loop back to the builder under the validator Critical limit; the builder re-runs the UI step, then the next pass re-runs the orchestrator-owned gates, the UI gate, and validator.

Because the gate runs inside the pass, the final `verification_completed` and `handoff_prepared` carry the disposition the run ends with.

Spawn `validator`. Inputs: story + brief + both builder summaries + changed-file diff or file list + test-verifier's coverage report from Step 5 + orchestrator-owned gate evidence when present, including `ui-gate-result.md`.
Save to `07-validator.md` — this is now the single file holding both the coverage report and the gap analysis (see `agents/validator.md`'s "Output contract").

`validator` re-derives each criterion's verdict from the evidence text rather than trusting test-verifier's label (see `agents/validator.md`'s "Mechanical AC roll-up rule"), checks the gate-owner plan and evidence, and files a Critical finding for any gate cited as evidence with no negative control on record. Preserve one row per criterion, with its outcome, evidence references/source categories, and any pending check/owner; do not replace rows with ranges. Append `verification_started` immediately before the pass's first gate: the UI gate when it runs, otherwise validator (on a loop-back re-run, before the gate re-run; see Step 5) and, after each validator result, `verification_completed` with `report_ref: 07-validator.md` and the same outcomes as the report. The last one is the final validation snapshot; `handoff_prepared` and `run_completed` both point to that event. Treat findings the same as any other:

Handle findings:
- **Critical**: loop back to the appropriate builder. After the fix, re-run the orchestrator-owned gates (see Step 5), then validator. Repeat until no builder-fixable Critical findings remain. A Critical finding whose only gap is an environment-pending check (see Step 5) is not sent to a builder; it stays open in `07-validator.md` and the Checkpoint 3 summary, and keeps the run from `PR_READY`.
- **Important**: present all of them to the user as one numbered [batch](#asking-the-owner-one-batch-never-serial), each with a recommendation, never one finding at a time. Ask: fix now (loop) or accept (continue, where the existing workflow permits)? If a gap is accepted, resolve that checkpoint as `accepted_with_gaps` and list the criterion IDs; keep their outcomes `PARTIAL`/`PENDING`/`FAIL` as actually verified. Hard stops remain hard stops. At `guided`/`autonomous`: run one automatic fix round (counts against the validator loop limit); anything still open is listed in the Checkpoint 3 summary rather than blocking.
- **Minor**: report only. User reviews at the final checkpoint.

Decide the disposition here, then append `handoff_prepared`. Set `PR_READY` only when every in-scope criterion is `PASS` or `NOT_APPLICABLE` (with its reason), required gates are enforced, and, in enforced mode with the UI trigger fired, the last UI gate run exited 0. Use `HANDOFF_WITH_ACCEPTED_GAPS` only after the explicit human resolution. To hand off past a failed or `PENDING` UI gate, that resolution must be a named human decision listing each `[UI]` criterion accepted unverified, recorded in `00-approvals.md` and the Checkpoint 3 summary. There is no blanket waiver, and no autonomy level auto-approves it. Otherwise a completed handoff with unresolved or failed work is `NOT_READY`.

### Step 7 — Hand off

Before presenting Checkpoint 3, invoke the [run-feedback skill](../run-feedback/SKILL.md) against this feature's state directory. It appends its section to `08-feedback.md`, including a summary of `ui-gate-result.md` when present (mechanical checks only — event-log integrity, timing, acceptance outcomes, evidence markers/sources, gate enforceability, and the rest of its check table) and, when the hub is present locally, files any hub-actionable finding to its feedback inbox. Fold its ~600-word Part A scorecard into the Checkpoint 3 summary below as one more section — do not present it as a separate checkpoint, and do not let the chain block on anything it finds (that's `validator`'s job, already done in Step 6).

The scorecard reports time-to-PR-ready, agent invocation time, human wait, stage/verification durations, retry counts, and final disposition only when the event stream supports them. It separately reports the final per-criterion outcome counts and evidence-marker scan. A clean marker scan is never an acceptance result. Legacy or incomplete history is labeled as such rather than treated as a failed run or a complete baseline.

**🛑 CHECKPOINT 3 — Summarize for the user:**
- Final disposition: `PR_READY`, `HANDOFF_WITH_ACCEPTED_GAPS`, `NOT_READY`, or `STOPPED`
- If any decision was auto-approved: an **Auto-approved decisions** section first, built from `00-approvals.md` (checkpoint, level, risk triggers present)
- The derived tier (`Tier: n`) and the reasons the script printed, so the PR skills can record it in the PR body
- What was built (one paragraph)
- Files changed (count + folder breakdown)
- Tests added (count + acceptance criteria covered), listing each criterion that is not `PASS` with its outcome and any pending check and owner
- Validator findings still open (with the user's accept/defer choices)
- UI gate, from `ui-gate-result.md`: mode, then skipped, passed, `PENDING`, or failed, plus any `[UI]` criteria a human accepted unverified
- Run-feedback's scorecard (Part A of `08-feedback.md`), plus a note naming how many Part B hub-change proposals exist and whether they were filed to the hub's inbox
- The local branch name and a suggested PR title

The chain stops here at every autonomy level — Checkpoint 3 gates nothing. In batch mode this summary is replaced by one combined hand-off when the batch finishes, or by a short `RESUME.md` summary at a `--limit` segment stop (see [Batch mode](#batch-mode)). The hub never opens PRs on its own — the human reviews the diff and runs `gh pr create` (or equivalent).

## Loop control

Hard limits to prevent thrashing:

| Step | Max iterations | Action when exceeded |
|---|---|---|
| Config gate (Step 0) | 3 | Stop. Do not run the chain unconfigured — ask the user to fix `.agenthub-config.yaml` by hand |
| Trivial-tier escalation (Step 1.5) | 1 per feature | An escalated feature does not re-attempt trivial — it runs the standard chain from that point on, no exceptions |
| Story checkpoint | 3 | Ask if the feature is well-defined enough to proceed |
| Spec checkpoint | 3 | Ask if the story needs to be revised |
| Agent budget / stall (see [launch contract](#agent-launch-contract-and-monitoring)) | 2 resumes per agent invocation | Stop; show the user the partial artifact and ask whether to relaunch narrower, change model, or abandon |
| Backend ↔ frontend handoff (sequential mode) | 3 | Pause; the brief's API design is likely wrong |
| Backend/frontend contract-check (parallel mode) | 3 | Pause; the brief's API section is likely imprecise despite being marked `high` confidence |
| Test failures per criterion | 3 | Pause; the brief or the criterion is likely wrong |
| Validator critical findings (including UI gate failures) | 3 | Pause; something fundamental is off |

When a limit hits, do not push past it. Stop and surface the question to the user.

## Retry strategy — escalating context

A retry that gets the same context as attempt 1 will produce the same mistake. Vary what the retrying agent sees so each attempt has a fresh angle:

| Attempt | Context provided to the retrying agent |
|---|---|
| 1 (initial) | Approved brief + researcher's findings + project CLAUDE.md (the full kit) |
| 2 (first retry) | The specific failure (criterion number or validator finding) + the files the agent changed in attempt 1 + a one-paragraph summary of attempt 1. **Not** the full brief — narrow the focus. |
| 3 (second retry) | Attempt-2 context + full failure traces + a one-paragraph summary of "what attempts 1 and 2 tried and why each failed." Root-cause mode. |
| 4+ | Stop. Pause and ask the user — the problem is upstream (story or brief), not in the implementation. |

This applies to all retry loops: backend-builder retries (test failures, validator findings), frontend-builder retries (same), and the backend↔frontend handoff or contract-check (whichever mode Step 4 ran in).

## Loop integration

The feature-factory follows the generic [loop-engine protocol](../loop-engine/SKILL.md) at 5 points. Each maps to the loop engine's 5-phase cycle (DISCOVER → PLAN → EXECUTE → VERIFY → ITERATE) with explicit configuration.

**Autonomy and loop points 0–2.** At `guided`/`autonomous` a human-approval verifier is replaced by the mechanical conditions in [docs/autonomy-guide.md §3](../../docs/autonomy-guide.md#3-auto-approval-conditions) when they all hold; otherwise the loop point runs in `checkpointed` mode exactly as written below.

### Loop point 0 — Trivial-tier accept/escalate checkpoint (Step 1.5)

**Loop: invoke loop-engine protocol.** Only runs when the researcher suggests `trivial`; a `standard` suggestion skips straight to Loop point 1.

- Goal: User accepts the trivial fast path, or explicitly escalates to the standard chain
- Success criteria:
  1. The researcher's scope read and named file were shown to the user
  2. User explicitly chose accept or escalate
- Verifier: human approval
- Max iterations: 1 (this is a binary choice, not a revision cycle — there is nothing to iterate on)
- Mode: `checkpointed`
- On CONVERGED (accept): mark `tier: trivial` in `00-config-resolved.md`, skip to Step 4
- On CONVERGED (escalate): proceed to Step 2 as a standard-tier run
- On PAUSED_FOR_HUMAN: present the scope read and ask: accept fast path, or escalate to standard?

### Loop point 1 — Story checkpoint revisions (Step 2)

**Loop: invoke loop-engine protocol.**

- Goal: User approves the user story and acceptance criteria
- Success criteria:
  1. Story covers the feature description completely
  2. Acceptance criteria are numbered and verifiable
  3. User explicitly approves
- Verifier: human approval
- Max iterations: 3
- Mode: `checkpointed`
- On CONVERGED: add `STATUS: APPROVED` to `02-story.md`, proceed to Step 3
- On STOPPED_AT_LIMIT: ask if the feature is well-defined enough to proceed
- On PAUSED_FOR_HUMAN: present the story and ask: approve, request changes, or reject (batch mode: hold it for the [segment approval](#segment-approval) list)

### Loop point 2 — Spec checkpoint revisions (Step 3)

**Loop: invoke loop-engine protocol.**

- Goal: User approves the technical brief
- Success criteria:
  1. Brief covers data model, API changes, frontend changes, and file-level plan
  2. No anti-patterns flagged by the researcher
  3. No scope creep beyond the story
  4. User explicitly approves
- Verifier: human approval
- Max iterations: 3
- Mode: `checkpointed`
- On CONVERGED: mark `STATUS: APPROVED`, proceed to Step 4
- On STOPPED_AT_LIMIT: ask if the story needs to be revised (back to Loop point 1)
- On PAUSED_FOR_HUMAN: present the brief with callouts for contract mistakes (batch mode: hold it for the [segment approval](#segment-approval) list)

### Loop point 3 — Backend ↔ frontend reconciliation (Step 4)

This is a `loop-back` edge inside the Step 4 graph node (see "Graph integration" below); which trigger fires depends on which mode Step 4 ran in.

**Sequential mode — loop: invoke loop-engine protocol.**

- Goal: Frontend-builder accepts the API contract from backend-builder
- Success criteria:
  1. Frontend-builder does not report an API mismatch
  2. Both builder summaries are complete
- Verifier: frontend-builder's feedback (agent verifier)
- Max iterations: 3
- Mode: `hybrid`
- On CONVERGED: proceed to Step 5
- On STOPPED_AT_LIMIT: pause — the brief's API design is likely wrong
- On PAUSED_FOR_HUMAN: present the mismatch and ask whether to fix the brief or adjust the API

**Parallel mode — loop: invoke loop-engine protocol.**

- Goal: Backend's actual API and frontend's assumed API both match the brief's API section
- Success criteria:
  1. Contract-check (`04b-contract-check.md`) reports no mismatch between brief, backend summary, and frontend summary
  2. Both builder summaries are complete
- Verifier: contract-check gate — a command/agent diff against the brief's literal API section (a reality anchor, not one builder's opinion of the other's code)
- Max iterations: 3
- Mode: `hybrid`
- On CONVERGED: proceed to Step 5
- On STOPPED_AT_LIMIT: pause — the brief's API section is likely imprecise despite being marked `high` confidence; consider re-running Step 4 in sequential mode for this feature
- On PAUSED_FOR_HUMAN: present the mismatch (brief vs. backend vs. frontend) and ask whether to fix the brief or one of the builders

### Loop point 4 — Test failure → builder fix (Step 5)

**Loop: invoke loop-engine protocol.**

- Goal: Failing or builder-fixable PARTIAL acceptance criterion reports a genuine `PASS` (an environment-pending criterion is carried to validation, not looped)
- Success criteria:
  1. The specific criterion reports `PASS` on re-run, with no sub-check evidence labelled `synthetic`/`reused`/`not executed`/`pending` and no `UNENFORCED` gate behind it (mechanical AC roll-up rule)
  2. No regressions in previously passing criteria
- Verifier: test-verifier re-run (focused tests + configured fast suite; relevant slow suite when required; otherwise `test.command`)
- Max iterations: 3 per failing or builder-fixable PARTIAL criterion
- Mode: `autonomous`
- On CONVERGED: continue to next failing criterion or proceed to Step 6
- On STOPPED_AT_LIMIT: pause — the brief or the criterion is likely wrong
- On PAUSED_FOR_HUMAN: present the criterion, all 3 attempts, and ask whether the brief needs revision

### Loop point 5 — Validator critical → builder fix (Step 6)

**Loop: invoke loop-engine protocol.**

- Goal: No builder-fixable Critical findings remain in the validator report
- Success criteria:
  1. Validator re-run reports zero builder-fixable Critical findings (environment-pending gaps stay open for Checkpoint 3; they are not loop failures)
  2. No new Critical findings introduced by the fix
- Verifier: validator re-run (agent verifier)
- Max iterations: 3
- Mode: `autonomous`
- On CONVERGED: proceed to Step 7 (hand off)
- On STOPPED_AT_LIMIT: pause — something fundamental is off
- On PAUSED_FOR_HUMAN: present all Critical findings and ask what to do

### State integration

The `run-events.jsonl` stream records loop phase starts/completions and checkpoint waits/resolutions at the time they happen, with one sequence shared across the run. Append each event before advancing to the next phase or stage. Do not infer past events from files. Compatibility and the read-only treatment of `loop-state.jsonl` are defined in [Run Event Contract](../loop-engine/run-event-contract.md).

The escalating context strategy from the "Retry strategy" section above maps directly to the loop engine's standard escalation: attempt 1 full context, attempt 2 narrow, attempt 3 root-cause, attempt 4+ stop.

See the [loop framework diagram](../../diagrams/04-loop-framework.md) for a visual overview and the [loop guide](../../docs/loop-guide.md) for the full protocol reference.

## Graph integration

Step 4 (backend-builder + frontend-builder) follows the generic [graph-engine protocol](../graph-engine/SKILL.md): a `parallel-fanout` edge from the approved brief's API section (the contract) to both builders, gated by a fan-in contract-check, with the mode chosen per-feature by `build.parallel-builders` + the brief's `API contract confidence`. Every other step in the chain remains a plain sequential edge — the graph structure only branches at this one point.

| Graph concept | Feature-factory Step 4 |
|---|---|
| Contract | The approved brief's API changes section |
| Parallel nodes | `backend-builder`, `frontend-builder` |
| Fan-in gate | Contract-check (`04b-contract-check.md`) — command/agent diff, not an LLM opinion |
| Loop-back | Back to whichever builder drifted, via loop-engine, max 3 round trips |
| Reality anchor | The brief's literal text (fixed at Checkpoint 2, not re-interpreted by either builder) |

See the [graph engine diagram](../../diagrams/05-graph-engine.md) for the visual and [docs/graph-guide.md](../../docs/graph-guide.md) for when parallelizing a pair of nodes is safe versus when it's a race condition in disguise.

## Autonomy levels

`workflow.autonomy` in `.agenthub-config.yaml` (or `--autonomy <level>`) sets how many checkpoints wait for a human. Default `supervised` — behaviour exactly as documented in the steps above.

- **`supervised`** — every checkpoint asks.
- **`guided`** — Step 1.5, Checkpoint 1 and Checkpoint 2 auto-approve when their mechanical conditions hold and no risk trigger is present; otherwise they ask, naming the failed condition. Validator `Important` findings get one automatic fix round.
- **`autonomous`** — as `guided`, but risk triggers only pause the run when listed in `workflow.stop-on`.

**Risk tiers (`guided` and `autonomous` only).** Each run derives `Tier: 0|1|2|3` (see [docs/autonomy-guide.md §3a](../../docs/autonomy-guide.md#3a-risk-tiers)): Tier 0 documentation and planning prose runs with no checkpoint approval; Tier 1 auto-approves Checkpoint 2 on a `ready` story; Tier 2 has one checkpoint, the brief, auto-approved when no Tier 3 trigger fires; Tier 3 (schema, auth, tenant isolation, money movement, migration, data deletion, secrets) keeps full human checkpoints. A trigger always raises the tier. At `supervised` the tier is recorded but every checkpoint asks.

**Hard stops pause `guided` and `autonomous` runs and are never auto-approved:** invalid/missing config, any open question, a brief file path outside the resolved scopes, any exhausted loop limit, and any acceptance criterion still `PARTIAL`/`FAIL`/`UNENFORCED` after its retries. An environment-pending `PARTIAL` or `PENDING` criterion is not retried and is not a hard stop; it is carried to Checkpoint 3 and prevents `PR_READY`. Full list, auto-approval conditions, risk-trigger vocabulary and audit-trail format: [docs/autonomy-guide.md](../../docs/autonomy-guide.md).

Every auto-approval is recorded — `STATUS: AUTO-APPROVED` on the artifact, a row in `00-approvals.md`, and a section at the top of the Checkpoint 3 summary — so nothing is approved invisibly.

## Batch mode

`/feature-factory --batch <roadmap.md> [--autonomy guided|autonomous] [--limit N]` runs a list of features on one approval, in segments of at most `N` features per invocation. `N` resolves as `--limit` flag > `workflow.batch-limit` > **3**; `all` (or `--limit 0`) disables the cap. Requires `guided` or `autonomous`; at `supervised`, ask the user to pick one.

1. **Preconditions.** Step 0 runs once per invocation. If `git status --porcelain` is non-empty, stop (hard stop H6) — per-feature diffs can't be isolated.
2. **Parse** the roadmap: each top-level bullet or `##` heading is a feature, in order; an optional `depends-on: <n>` line marks a prerequisite. Write `<project>/.claude/feature-factory/_batch/<batch-slug>/batch.md` — a table of `# | feature | slug | status` (`pending | running | done | stopped | skipped | blocked`). On re-invocation, read the existing `batch.md` instead of re-parsing, and also read `_batch/<batch-slug>/carry-forward.md` if present.
3. **Brief the segment before the first build.** The segment is the next `min(N, 3)` `pending` features. Run Steps 1–3 for each, in order, changing no code and pausing at no checkpoint or open question (H2): those questions go into the approval list. A trivial or Tier 0 feature is only researched here; it is not built until the list is answered. A feature that depends on an earlier one in the segment is briefed with that brief as an input. See [Segment approval](#segment-approval).
4. **🛑 BATCH CHECKPOINT (the only routine approval)** — one numbered approval list for the whole segment, plus the autonomy level, the segment limit, the hard-stop list, and the git behaviour (local branch `batch/<batch-slug>`, one local commit per completed feature, nothing pushed). The owner answers once: approve, edit, or abort.
5. **Run each feature sequentially** — never in parallel, features share the working tree — through Steps 4–7 under the chosen level, using the approved story and brief, each with its own state directory and run-feedback scorecard. Update `batch.md` the moment a status changes. After a feature completes, commit it locally, then append to `carry-forward.md` any decision or interface fact later features depend on (exports, response shapes, naming rules, accepted gaps) — one short bullet each, never a transcript.
6. **Segment limit.** Count features that reach `done` during *this invocation* (features already `done` on entry, `skipped`, and `blocked` do not count). Right after a feature's commit and `batch.md`/`carry-forward.md` updates, if the count equals `N` and any feature is still `pending`, stop cleanly — the tree is clean and all state is on disk. Write `_batch/<batch-slug>/RESUME.md` (the exact re-invocation command with the same flags, the branch to verify, the next pending feature number, and the one-line status of every `done` feature) and print its contents. Do not start the next feature. If the segment ends and the count is below `N` with features still `pending`, go back to step 3 for the next segment. This is a normal stop, not a hard stop: do not mark anything `stopped`. The limit never overrides a checkpoint, so a feature waiting at a human checkpoint or hard stop pauses there regardless of the count.
7. **On a hard stop**, mark the feature `stopped`, pause the batch, and ask: resume after the fix, skip it (features that `depends-on` it become `blocked`), or abort. Never continue past a stopped feature on your own. The one exception is a re-stop for a changed brief ([Segment approval](#segment-approval)).
8. **Hand-off:** when no `pending` feature remains, one combined summary instead of per-feature Checkpoint 3s — per-feature status/files/tests/open validator findings, the merged **Auto-approved decisions** section (across all segments, built from each feature's `00-approvals.md`), and each scorecard's headline line. A segment stop prints only the short `RESUME.md` summary, not the combined hand-off.
9. **Resume:** re-invoking with the same roadmap reads `batch.md` and skips `done` features; each invocation gets a fresh `N`. Starting each segment in a new session keeps the context window small — the orchestrator restores everything it needs from `batch.md`, `carry-forward.md`, and the per-feature state directories, not from conversation history.

### Segment approval

Single-feature mode is unchanged. In batch mode this replaces the per-feature Checkpoint 1 and 2 pauses.

**The list** has one entry per story: a brief summary (3 lines at most), tier, risk triggers, whether it trips `stop-on` or Tier 3, and its open decisions as [`Q<n>` items with recommendations](#asking-the-owner-one-batch-never-serial), numbered across the segment. Every story is listed, including those that would have auto-approved.

**Recording.** After the owner's one reply, mark each approved story and brief `STATUS: APPROVED`, append its `00-approvals.md` row, and run once per story:

```
python3 <hub>/skills/feature-factory/segment-approval.py record --state _batch/<batch-slug>/approvals.json \
  --story <slug> --risk-line "<line>" --tier <n> --story-file <02-story.md> --brief-file <03-spec.md> \
  --file <change-plan path>... --decision "<question>"... --approved-at <date>
```

For a trivial or Tier 0 story there is no story or brief: pass `01-research.md` as both files, the risk line built from its §5, and its §2 files.

**During the build**, run the same script with `check` (same facts, re-read now; no `--approved-at`) before Step 4, again after any builder reports a change, and **always before the story's commit**, whatever was reported. For that last run, add as `--file` every changed or untracked non-test file from `git status --porcelain --untracked-files=all`. So that the orchestrator's own writes are not counted, commit the decision-log and planning edits made for the approval on the batch branch before the first story builds.

- Exit `0`: covered. Do not pause again for this brief.
- Exit `3` (material change) or `2` (no usable record): re-stop **this story only**. Mark it `stopped`, park any partial work with `git stash push -u -m <slug>`, mark stories that depend on it `blocked`, continue the others, then ask about the stopped ones together. After the answer, restore that story's work with `git stash pop`, or drop the stash if it is rejected, and `record` the new approval.

Escalations during build or review (hard stops, loop limits, validator findings) still stop as the other rules say.

**PR body.** The hand-off includes the output of `segment-approval.py cite --state _batch/<batch-slug>/approvals.json`, with one `--story <slug>` for each story the PR contains. Any PR opened for the batch must carry that section.

**Resume.** An approved story is not briefed or asked about again; `check` still runs before its build.

**Events.** Each feature keeps its own `run-events.jsonl`, records `execution_mode: batch`, and never uses the `batch-control` stage. Batch-level transitions — each invocation's start and end (including a `--limit` segment stop), the batch checkpoint, and hard-stop pauses — go to `_batch/<batch-slug>/run-events.jsonl`, as defined in the contract's [Batch runs](../loop-engine/run-event-contract.md#batch-runs) section.

Detail and rationale: [docs/autonomy-guide.md §5](../../docs/autonomy-guide.md#5-batch-mode--one-approval-for-a-roadmap).

## Learning directory (optional, project-local)

If `<project>/.claude/feature-factory/learning/` exists, the chain reads/writes three files:

| File | Owner | Use |
|---|---|---|
| `patterns.md` | researcher | Cached patterns from past runs — researcher reads at start, appends novelties |
| `selectors.md` | test-verifier | CSS/XPath/API paths reused across features |
| `failures.md` | validator | Recurring findings — spec-writer reads to avoid re-proposing patterns that previously failed |

The learning directory is per-project, not per-feature, and survives across chain runs. Whether to commit it (team benefit) or gitignore it (personal preference) is the project's call.

## State

All intermediate outputs persist under `<project>/.claude/feature-factory/<feature-slug>/`:

```
00-approvals.md        (one row per checkpoint decision — human or auto — appended as it happens; see autonomy guide §4)
00-config-resolved.md   (Step 0 gate output — the binding config for every later agent; carries `tier: trivial|standard` after Step 1.5)
run-events.jsonl        (versioned append-only run, stage, agent, checkpoint, loop, and verification events)
00-agent-launches.md    (one row per agent invocation: model, effort, justification, budget, output path — written before each spawn; see the launch contract)
01-research.md          (includes the Suggested complexity tier field read at Step 1.5)
02-story.md          (with STATUS: APPROVED or AUTO-APPROVED once approved — absent for a trivial-tier run unless it later escalates)
03-spec.md           (written by spec-writer itself: STATUS: DRAFT while in progress, then APPROVED or AUTO-APPROVED once approved; includes API contract confidence — absent for a trivial-tier run unless it later escalates)
04-backend-summary.md
04b-contract-check.md   (only in parallel mode)
05-frontend-summary.md
05-frontend-feedback.md  (only in sequential mode, if there was a mismatch)
06-orchestrator-evidence.md (only when the orchestrator owns verification gates; sanitized positive and negative-control evidence; a new section is appended after each Step 5/6 builder loop-back)
07-validator.md       (test-verifier's coverage report + validator's findings — no separate 06-coverage.md; see Step 5/6)
08-feedback.md        (run-feedback's mechanical scorecard + hub change proposals, appended; summarises ui-gate-result.md — see Step 7)
ui-gate-result.md     (only when the UI trigger fired: gate mode, exit code, tree checked, missing items — see Step 6)
ui/AC<n>.spec.ts      (only when the UI trigger fired: one Playwright spec per [UI] criterion)
screenshots/AC<n>.png (only when the UI trigger fired)
ui-results.json       (only when the UI trigger fired: per-criterion status, paths, timestamp, commit SHA, tested tree)
```

There is no `graph-state.json`. Step 4's node status and fan-in result live in this same listing — `04-backend-summary.md` present means backend-builder finished, `04b-contract-check.md` present (and its verdict) is the fan-in result — per graph-engine's "State tracking" section (`skills/graph-engine/SKILL.md`), which dropped the separate state file after it was found recording 2 of 7 nodes in one real run and, in another, contradicting the coverage report it was supposed to summarize. `run-events.jsonl` is the canonical timeline and loop log. Existing `loop-state.jsonl` files are legacy input only; never rewrite them.

This lets the chain resume cleanly if the session is interrupted. On resume: read the highest-numbered file present, identify the next step, continue from there. Because Step 5's report is no longer its own file, a resume landing between Step 5 and Step 6 has no `06-coverage.md` to pick up — re-run test-verifier and hand its report straight into validator, same as a fresh Step 5 → 6 pass. `06-orchestrator-evidence.md` without `07-validator.md` likewise means Step 5 is incomplete, not finished: re-run the orchestrator-owned gates and test-verifier, then validator. For a trivial-tier run, the absence of `02-story.md`/`03-spec.md` is expected, not a sign of interruption — check `00-config-resolved.md`'s `tier` field before assuming the chain crashed between Step 1 and Step 2.

`<feature-slug>` is the feature description lowercased, slugified, truncated to 40 chars (e.g., `invoice-reminders-for-overdue-invoices`).

## What this skill does NOT do

- Open a PR (the human handles checkpoint 3 hand-off)
- Modify CLAUDE.md (that's the drift loop, run separately after merge)
- Skip checkpoints because the user says "just do it". A checkpoint is skipped only through the configured autonomy level, and only when its mechanical conditions hold — never on the orchestrator's own judgment. At `supervised` (the default) every run gets at least one pre-build human gate plus Checkpoint 3; a trivial-tier run consolidates checkpoints, it never zeroes them at that level.
- Add agents to the chain at runtime (the chain is fixed; new agents go through hub planning)
- Auto-approve past a hard stop at any autonomy level, or let an agent (rather than a grep/count/diff on the artifacts) decide a checkpoint is safe to skip
- Push, or open a PR, in any mode — batch mode makes local commits only
- Proceed past Step 0 on an assumed or invalid config (use `--no-config` if you genuinely mean to)
- Spawn a builder that Step 0 or the brief already ruled out, just to have it report "N/A"
- Weaken test-verifier's negative-control requirement or validator's mechanical AC roll-up rule for a trivial-tier run — those gates cost the same regardless of tier

## Drift signals to record

Every run, note for the hub's drift loop:
- Any time a builder reported a "CLAUDE.md rules that would have helped" entry
- Any time the user rejected story or spec for the same reason twice
- Any time the validator caught a class of issue that wasn't in its default checks
- Any time Step 4 ran in parallel mode and the contract-check found a mismatch — signals `spec-writer` is over-confident marking `API contract confidence: high`
- Any time an auto-approved feature later hit a validator Critical or a hard stop — signals the risk-trigger heuristics (or the autonomy level for this project) are too loose
- Any time a trivial-tier run escalated mid-build — signals `researcher` is over-confident marking `Suggested complexity tier: trivial`; recurring escalations on the same kind of feature are a reason to tighten the tier heuristic in `agents/researcher.md`

These feed into hub agent updates. Surface them in the checkpoint 3 summary so the user can decide whether to update the hub now or batch later.
