# Plan: Agent runtime guardrails (v2, re-verified against raw transcripts)

**Status:** Phase 0 done. Phase 1 implemented in the working tree as v0.20.0 (uncommitted): launch contract and monitoring in `feature-factory` (referenced by `adaptive-engine`), `docs/agent-budget-guide.md`, `effort`/`maxTurns` frontmatter on 11 agents (the other three agents were left untouched), spec-writer `Write` carve-out, researcher confidence and do-not-read list, `CLAUDE.md`, template, `VERSION`, `CHANGELOG.md`. Deferred from Phase 1: the `workflow.agent-budgets` config key (needs the Step 0 gate and `config-gate-guide.md` changes; do it with the Phase 2 hooks that consume it). Phase 2 implemented as a separate commit: `hooks/agent-watch.py` (replay test flags the real transcript at minute 3.7, well inside the required 15), `hooks/agent-launch-gate.py` (strips per-call model/effort unless `[override: reason]`), `hooks/agent-budget.py` (spec-writer may write only `03-spec.md`), `tests/hooks/` with unit tests, sanitized fixtures and an end-to-end script, verified on 2.1.346. Hooks are Python rather than shell (no jq dependency). The optional per-agent read-count hook was not built (`maxTurns` and the watchdog cover it). Hooks wired into the maintainer's `~/.claude/settings.json` (backup kept, see the spike results). Maintainer decisions: keep the state dir in `.claude/` (documented auto-mode limitation, preflight warning, explicit orchestrator-save fallback, all implemented); defer the read-count hook; Phase 3 ships as v0.21.0.

**Release gate for v0.20.0 (do not tag or publish before this passes):** one real factory run with the hooks wired, in which (1) every agent launch is recorded in `00-agent-launches.md` with no per-call model/effort override unless tagged, (2) spec-writer's `03-spec.md` draft exists by minute 5, (3) `agent-watch.py` stays quiet (exit 0) for every agent in the run, and (4) the final brief is complete (all Checkpoint 2 sections present), and (5) the Step 0.5 `agent-hooks-check.py` result in `00-preflight.md` is OK. Fail-open detection added: `hooks/agent-hooks-check.py` + `agent-hooks.sha256` + a fail-open error log, run by Step 0.5; the maintainer's install passes it. Phase 3 (v0.21.0) additionally gets a `run-feedback` check that reads the recorded hooks result and flags runs where it was PROBLEM or absent. Phases 3 and 4 pending.
**Phase 1 deviations from this plan:** spec-writer ships at 15 min / `maxTurns` 30 / draft file by call 10 or minute 5 (maintainer decision; the 10-read rule was already in the uncommitted 1.8.0 edit and was kept). The budget table below shows the earlier fleet-based numbers; `docs/agent-budget-guide.md` is the current source.
**Supersedes:** the first draft of this file, which trusted the todo notes and the watchdog output without checking them.
**Revision:** v2.3 applies the maintainer decisions (spec-writer `Write` scoped to `03-spec.md`, spec-writer `maxTurns` 30, 15-minute watchdog primary), re-verifies S1-S4 on 2.1.346 and confirms S5. v2.2 adds the Phase 0 spike results (`llm-context/analysis/2026-12-15-phase0-spike-results.md`): S1-S4 confirmed on Claude Code 2.1.332, S5 partly, S6 not attempted. v2.1 folds in the 7-day fleet scan (`llm-context/analysis/2026-12-15-agent-week-scan.md`): stalls are Opus/xhigh-specific and healthy Sonnet runs use far more calls than the v2 caps allowed.
**Inputs:** `llm-context/todos/` (incident note, guardrails note, `spec-writer-diagnosis.txt`, `sub-agent-transcripts.txt`), the personal watchdog README and scripts in `~/bin/` (`agent-watch-dog-README.md`, `claude-agent-watch.py`, `agent-identity.sh`, `list-sessions-file.sh`; outside the repo), plus the raw transcripts under `~/.claude/projects/-Users-kangs-code-github-InvoiceGen/cdb0aa21-.../` and the Claude Code docs for subagents and hooks.

## 1. Verification ledger (what I re-checked, and what changed)

I recomputed every figure from the raw JSONL, and ran `claude-agent-watch.py` against all nine subagent transcripts of the run.

### Confirmed

| Claim | Evidence |
|---|---|
| spec-writer ran 56.0 min, 00:14:28Z to 01:10:29Z, ended by "[Request interrupted by user]" | transcript, meta `stoppedByUser: true` |
| 82 tool calls: 48 Read, 29 Grep, 5 Glob, 0 writes, 0 errors | 82 unique `tool_use` ids |
| Ran on Opus because the orchestrator asked for it | parent transcript: `Agent{subagent_type:"spec-writer", model:"opus"}`; meta `model:"opus"`; every response is `claude-opus-5-5` |
| Researcher took 3.9 min on Sonnet | 23:28:34Z to 23:32:27Z (the 4m50s in the incident note is the orchestrator's own timestamps, including overhead) |
| Hub `agents/spec-writer.md` already says `model: sonnet` | the frontmatter; the override was per call |
| Watchdog counts tool calls correctly (unique ids) | output matches my count exactly |
| Watchdog model, span, gap, meta fields | match |
| The prompt was large and told the agent to re-verify | 6,960 chars; "verify its file:line claims against the code" |
| A narrow retry works | see "New evidence" below |

### Wrong or unsupported (corrections to carry into the docs)

| Earlier claim | What the data says |
|---|---|
| "164 tool calls (96 Read, 58 Grep, 10 Glob)" | Doubled. 164 is the count of `attachment` rows (154 are hook results). Real: 82 |
| "115 model turns, every one ended in a tool call" | 115 is the count of assistant *content blocks*. There were 40 distinct model responses and 54 API requests |
| "about 166,500 output tokens" (note, README and watchdog output) | Overcounted 2.5x: usage is repeated on every content block of a message. Deduplicated by message id: **66,847** |
| "12 idle gaps of 2.6-6.6 min, about 49 of 56 min idle, probably extended thinking before each call" | The 49 min is real, but "thinking" is unsupported. Recorded thinking totals 9.1 min (33 blocks, longest 172 s). In the gaps the transcript holds an `api-request` with **no response recorded at all**: 14 of 54 requests have none, and those account for about 46 min. Only two requests were legitimately long (174 s / 18.9k tokens, 154 s / 16.3k tokens). The transcript has no error rows, so the cause (stalled or retried Opus requests, or responses that never completed) is **unknown** |
| "No cap on exploration" as the main cause | Secondary. 82 calls over 40 responses was ordinary pace: the first 11 requests (about 35 calls) took 40 seconds. The agent was killed in a wait state, not a read loop |
| Watchdog flags "exploring, not drafting" for a read-only agent with 0 writes | False positive for read-only agents by design. It also fires on the *finished* researcher ("68 read-only calls and still 0 writes") |
| Guardrails note: hook cannot identify the agent; "verify whether a running subagent can be steered" | Both are answerable now, see Section 3 |

### Watchdog script defects found (verified by running it)

1. `output_tokens` is summed per content block (2.5x inflated). Must dedupe by `message.id`.
2. Its warnings assume writes are the success signal, which is wrong for read-only agents. It ignores `finished` / `stoppedByUser` in the meta file.
3. It does not detect the actual failure signature: an `api-request` with no response for N minutes. The "largest gaps" line shows the gap but not that it is a missing response.
4. "idle" is computed against wall clock, so a finished agent reads as "last event 152 min ago".
5. `--watch` with no argument follows the newest transcript, which can switch to a different agent mid-watch.

### Fleet evidence (7-day scan, 143 subagent runs, 2 projects)

- Unanswered requests of 2+ minutes: **2 of 8 Opus/xhigh runs, 0 of 133 Sonnet runs.** The second case (tenant-hub spec-writer, 12-12, 3.0 min lost in a 32.8 min run) was never noticed.
- Healthy Sonnet runs are call-heavy: researcher p90 96 calls, spec-writer p90 104 (max 108) in up to 16 min, validator p90 68. Repeat reads are about zero, so this is breadth, not looping.
- Consequence: call-count caps must sit above p90 and act as a backstop only. The primary triggers are the unanswered-request stall and unjustified Opus/xhigh.
- All 8 Opus runs were pinned per call (3 spec-writers, 5 validators); average 21 min vs 5.2 min for Sonnet.

### New evidence (not in the earlier notes)

- **Effort level.** Every spec-writer response ran at effort `xhigh` on Opus. The incident note never mentions it. The retry ran Sonnet at `medium`.
- **The retry is the A/B.** `agent-a47dd3...` (spec-writer, `model:"sonnet"`, `effort:"medium"`, 3.9k-char prompt with a 10-call cap and "compact sections only") finished in **1.2 min** with 4 reads and produced the approved `03-spec.md` (12.6 KB). Confounded: it changed model, effort, cap, trust-the-research instruction and brief size at once, so it shows the fix works, not which part mattered.
- **The orchestrator already improvised a watchdog**: `Monitor` with `sleep 300; echo ...` reminders plus manual `TaskStop`. These are timers, not progress checks (they cannot see tool counts or a missing response). It stopped the agent at 01:10 only because the user interrupted.
- **Subagents get the same hooks as the parent.** The transcript shows `PreToolUse:Read/Grep` and `PostToolUse` hook results inside the subagent, so hook enforcement is feasible.
- **Unrelated noise:** the Context Mode plugin hook fails on every tool call ("needs Node 24.15.0 or newer; you have v22.23.1"), about 50 ms each. Not causal, but it pollutes every transcript and hides real hook output.
- **Later stages were healthy**: backend 4.4 min, frontend 1.4 min, test-verifier 8.3 min, validator 0.8 min, all on Sonnet. The failure was isolated to Opus/xhigh with a very wide prompt.

## 2. Revised root-cause statement

1. **Model and effort were chosen per call, with no rule.** The orchestrator passed `model:"opus"` (and inherited `xhigh` effort). Per the Claude Code docs the per-invocation `model` parameter outranks the agent file's `model:` field, so the hub's `model: sonnet` could not protect anything.
2. **The task was wide and told the agent to re-verify**, which invites a long reasoning-heavy exploration.
3. **Most of the 56 minutes were stalled or unanswered Opus requests**, not tool use. Whatever the cause, nothing watched for "request sent, no response for N minutes".
4. **No partial output.** The agent was read-only and answers only at the end, so killing it lost everything.
5. **No progress signal.** The orchestrator waited on the completion notification; the later `sleep` Monitors are timers only.
6. **Metrics were wrong** (doubled counts, inflated tokens), which made the problem look like an exploration loop and pointed the first fixes at read caps.

Consequence for priorities: read-call caps are secondary and must be set above healthy p90 (see the fleet scan). The primary fixes are model/effort routing, a response-stall watchdog, native `maxTurns`, and recoverable partial output.

## 3. Open questions resolved by research

| Question | Answer | Status |
|---|---|---|
| Can a PreToolUse hook identify the calling subagent? | Yes: `agent_id`, `agent_type`, `effort.level`, `transcript_path` in the input inside a subagent; absent for the parent's own calls | **Verified (S1)** |
| Can a running subagent be stopped and nudged? | `TaskStop` stops; `SendMessage` resumes a stopped, finished or turn-limited agent with context. Messaging a still-running agent is untested | Resume verified from harness text; running-agent nudge **verified (S5, 2.1.346)**: `SendMessage` is queued for the agent's next tool round, so it cannot unstick a request that is itself stalled; use `TaskStop` for that |
| Is there a native cap? | `maxTurns` counts model responses, not tool calls (10 parallel reads = 1 turn). At the limit it returns partial output marked PARTIAL with a resume hint | **Verified (S2)** |
| Does frontmatter pin model and effort? | No. Per-call `model` and `effort` override frontmatter; frontmatter applies only when the call passes none | **Verified (S3)** |
| Can the parent's override be blocked mechanically? | Yes: PreToolUse matcher `Agent` sees `tool_input.model/effort` and `updatedInput` can strip them, making the agent fall back to frontmatter | **Verified (S4)** |
| Why did the requests go unanswered? | Unknown; Opus/xhigh-specific in the fleet data | **Open (S6)** |

## 4. Design principle

Enforce in layers, strongest first, and never rely on a prompt alone:
1. **Native settings** (frontmatter `model`, `effort`, `maxTurns`, `tools`; env force flags).
2. **Hooks** (PreToolUse on `Agent` for model/effort/launch contract; PreToolUse on tools for path scope and read caps).
3. **Watchdog** (external, transcript-based, detects stalls the other layers cannot).
4. **Prompt rules** in the skills and agent bodies, so well-behaved runs never hit the layers above.

Calibration rule: any call or time cap sits above the healthy Sonnet p90 from fleet data; the stall and unjustified-Opus rules do the real work.

Everything stays generic and optional for consuming projects. Mechanical layers are Claude Code specific; the markdown rules also ship to Devin, Copilot and Gemini.

## 5. Work plan

### Phase 0: spikes (done for S1-S4; results in `llm-context/analysis/2026-12-15-phase0-spike-results.md`; S5 running-agent steering and S6 remain open)

Run before committing to hook and frontmatter designs; each is a small throwaway experiment in a scratch project.

| Spike | Question | Method | Decides |
|---|---|---|---|
| S1 | Exact PreToolUse payload inside a subagent | probe hook that appends stdin JSON to a temp file; run a trivial subagent | 5.4 hook design |
| S2 | What does `maxTurns` count? | subagent with `maxTurns: 3` doing 10 parallel reads | whether it is a usable read/time cap |
| S3 | Frontmatter `effort` vs per-call effort; frontmatter `model` vs per-call | spawn with conflicting values, read `effort`/`model` from transcript rows | whether frontmatter alone pins them; also whether `xhigh` effort comes from the model choice or the session (all 8 fleet `xhigh` runs were Opus) |
| S4 | Does a `PreToolUse` `Agent` hook see and rewrite `model`/`effort`? | probe hook that logs, then one that rewrites `opus` to `sonnet` | 5.3 model gate |
| S5 | Stop then `SendMessage` resume on a running background agent | stop mid-run, send "write now", observe | 5.5 escalation ladder |
| S6 | Reproduce the unanswered-request signature | run a deliberately heavy Opus/xhigh task, watch for `api-request` without response; compare with `/status` and any error log | whether the stall is Opus/xhigh specific or an API retry issue |

S6 may not reproduce; if so the watchdog still ships because the signature is detectable regardless of cause.

### Phase 1: orchestrator rules and agent contract (markdown only, one PR, v0.20.0)

**1.1 Launch contract (`skills/feature-factory/SKILL.md`, referenced by `skills/adaptive-engine/SKILL.md` and `agents/planner.md`).**
Before every Agent spawn the orchestrator writes and logs: `agent, model, effort, model_justification, budget_minutes, max_turns, first_artifact_by_minute, output_path, trusted_inputs, required_sections`. Rules:
- **Do not pass `model` or `effort` unless overriding the agent file.** Default is the agent's frontmatter.
- Opus (or effort above `medium`) needs a justification from a closed list (`architecture | security | recovery-after-failure`) and is logged. A first attempt is never `recovery`.
- Opus gets a narrow, timeboxed question, never the whole brief. Sonnet drafts; Opus reviews one decision.
- Prompts may not ask for wholesale re-verification of a trusted input (spot-check at most 5 claims).
- Required sections are limited to what the next checkpoint approves.
- Launch uses `run_in_background: true` for any agent over a few minutes, so the orchestrator can monitor and stop it.

**1.2 Frontmatter additions (all agents).** Add optional `effort` and `maxTurns` to the schema in `CLAUDE.md` and `templates/agent-template.md`; the installers copy them as-is. Frontmatter is only the default: per-call values override it (S3), so enforcement is the launch gate (2.2). `maxTurns` counts model responses (S2), so values come from fleet request counts (Sonnet p90 / max), with roughly 2x margin: researcher 80, spec-writer 30 (decision; fleet p90 is 42, so about one healthy run in four will be interrupted and resumed via `SendMessage`, re-tune after real runs), validator 60, test-verifier 140, backend-builder 45, frontend-builder 40, story-writer 20. `effort: medium` for researcher, spec-writer, validator and story-writer; builders and test-verifier keep the session default. A turn-limited agent returns partial output and can be resumed with `SendMessage`.

**1.3 `agents/spec-writer.md` (1.8.0 to 1.9.0).**
- **Decision: add `Write`, scoped by the budget hook (2.3, now required for this agent) to `<run state dir>/03-spec.md`; every other Write/Edit is denied and the agent has no Bash.** Rationale: `maxTurns` partial output does not survive a manual interrupt or crash, which is how the incident ended.
- "Write-first rule": skeleton with every required section and `OPEN:` markers once the story, research and config are read (healthy runs read 50-100 files, so no tight read count), and no later than minute 8; then refine in place. At budget, return the partial brief plus blockers.
- "Trusted inputs": treat `01-research.md` as accurate; spot-check at most 5 low-confidence claims.
- Tier-sized brief. Evidence from the successful retry: the checkpoint needed data model, API shapes, file list with scope tags, exact out-of-scope paths and the gate-owner plan. Per-AC test detail stays in test-verifier. Keep sections 7 and 8 of the current brief (test impact, gate ownership with negative controls) but shorten them, because test-verifier and validator consume them.

**1.4 `agents/researcher.md` (minor bump).** Fixed-schema handback: claims table (file:line, confidence), files-to-touch, do-not-read list, open questions. Makes "trusted input" safe and gives downstream agents a read list.

**1.5 Budget guide.** New `docs/agent-budget-guide.md` (modelled on `docs/test-tiering-guide.md`): budgets, escalation ladder, how to stop and resume, calibration procedure. Starting budgets, from this run's actuals plus margin:

| Agent | Healthy Sonnet p90 (fleet) | Time budget | Call backstop | First artifact |
|---|---|---|---|---|
| researcher | 6.3 min, 96 calls | 12 min | 150 | report at end acceptable |
| spec-writer | 15.8 min, 104 calls | 25 min | 150 | skeleton by minute 8 |
| validator | 6.6 min, 68 calls | 15 min | 100 | findings file by minute 8 |
| test-verifier | 22.1 min, 81 calls | 40 min | 130 | first test by minute 15 |
| backend-builder | 4.4 min, 27 calls | 15 min | 60 | first diff by minute 8 |
| frontend-builder | 3.4 min, 21 calls | 15 min | 50 | first diff by minute 8 |
| story-writer | 6.8 min, 15 calls | 12 min | 40 | draft at end acceptable |

The time budget stops a run only together with the stall rule or the user's say-so; at 50% and 80% it raises a heartbeat and a warning. Opus or effort above `medium` runs get a tighter 15-minute budget and require the justification in the launch contract.

Optional project override: `workflow.agent-budgets` in `.agenthub-config.yaml` (additive; validated by the Step 0 gate; absent means defaults).

**1.6 Orchestrator monitoring rule (markdown part).** Replace "wait for completion notification" with a polling step (uses the watchdog from Phase 2, or `Monitor` where scripts are unavailable) and the escalation ladder:

| Trigger | Action |
|---|---|
| Request with no response for 3 min | Flag a stall (primary trigger); warn user with elapsed time, model and effort |
| 5 min, no artifact | Warn; stop and resume with "write the draft now" (S5 permitting) |
| 50% / 80% of budget | Heartbeat line, then warn user |
| `maxTurns` or budget reached | `TaskStop`, salvage partial artifact or partial return, offer resume or retry on a cheaper model |
| 2x budget or no artifact | Trigger a short postmortem note |

A timeout with partial output is a normal, recoverable outcome; generate the resume prompt from saved state (extends the existing State/resume section).

### Phase 2: mechanical enforcement (after spikes)

**2.1 Watchdog `hooks/agent-watch.py` (promoted from the todo, defects fixed, with tests).**
- Dedupe usage by `message.id`; count unique `tool_use` ids; report API requests, responses and unanswered requests.
- New stall rule: an `api-request` with no assistant/`SubagentHandback` row for over N seconds (default 180). This is the actual incident signature.
- Read `.meta.json`: skip `finished`, report `stoppedByUser`, show model, effort, agent type.
- Agent-aware thresholds from the budget table; no "0 writes" warning for read-only agents, which instead use elapsed time and unanswered requests.
- `--agent <id>` pins a run for `--watch`; `--json` for the orchestrator; escalation at 50/80/100% of budget; optional `--artifact <path>` existence/size check.
- Content-free: timestamps, ids, tool names, model, token counts only.
- Tests with fixture transcripts shaped like this run: the 56-minute spec-writer (must flag the stall at the first unanswered request over threshold) and the finished researcher (must stay quiet).

**2.2 Model/effort gate hook (`hooks/agent-launch-gate.sh`, PreToolUse matcher `Agent`).** Verified feasible in S4. Reads `tool_input.subagent_type/model/effort`; when the launch contract (a `launch.json` in the state dir, or env) lacks a justification, strips `model`/`effort` via `updatedInput` (agent falls back to frontmatter) and logs the event. Opus or effort above `medium` with a justification passes through. Fallback for hosts without hooks: the written orchestrator rule, or `CLAUDE_CODE_SUBAGENT_MODEL` plus `_FORCE` as a project setting.

**2.3 Budget hook (`hooks/agent-budget.sh`, PreToolUse on Read/Grep/Glob).** Optional and lower priority now that `maxTurns` exists. Uses `agent_id`/`agent_type` (S1, verified) to count calls per agent in the state dir and deny past the cap with "Exploration budget exhausted. Write the draft now; list gaps as OPEN questions." Also restricts Write/Edit to the agent's output path. Fail-open if identity is missing, since the watchdog is the backstop. Likely redundant for read caps if S2 shows `maxTurns` is adequate; keep it for path scoping.

**2.4 Installer wiring.** `install.sh`/`install.ps1` ship the hooks and script as opt-in with a documented `settings.json` snippet, like `block-secrets.sh`. Gemini/Devin/Copilot syncs get the markdown only; the guide states the limitation.

### Phase 3: metrics and feedback

- **3.1 Run event contract** (`skills/loop-engine/run-event-contract.md`): per agent invocation add `model`, `effort`, `model_justification`, `budget_minutes`, `actual_minutes`, `api_requests`, `unanswered_requests`, `tool_calls_by_type` (unique ids), `output_tokens` (deduped), `artifact_path`/`artifact_bytes`, `stop_reason` (`completed | budget | maxTurns | user-stop | stalled`). Require real-time append and correct order (`stage_started` before `agent_started`); a backfilled event must say so. In this run, events 1-6 share one timestamp and `agent_started` preceded `stage_started`.
- **3.2 `run-feedback` mechanical checks** (grep/count only): Opus or effort above medium without justification; agent over 2x budget; agent with no artifact; backfilled events; mismatch between logged model and transcript model.
- **3.3 Heartbeat line** at each checkpoint: per agent, elapsed, calls, last response time, artifact yes/no.

### Phase 4: calibration and housekeeping

- **4.1** Add this run as a case in `docs/feature-factory-evaluation-set.md`.
- **4.2** Controlled A/B of the one spec-writer task varying one factor at a time (model, effort, cap), since the retry changed all at once.
- **4.3** Recalibrate budgets and `maxTurns` from `run-events.jsonl` after 3-5 real runs.
- **4.4** Separate small fix outside the hub: the Context Mode plugin hook failing on Node 22 in every tool call.
- **4.5** Correct the todo notes (164, 115, 166k, "thinking") or add an errata header so they stop propagating; archive them to `llm-context/done/` after implementation.

## 6. Files touched

| File | Change |
|---|---|
| `skills/feature-factory/SKILL.md` | launch contract, model/effort rule, monitoring ladder, stop/resume |
| `skills/adaptive-engine/SKILL.md`, `agents/planner.md` | reference the launch contract |
| `agents/spec-writer.md`, `agents/researcher.md` | write-first, trusted inputs, handback schema, `effort`/`maxTurns`; version bumps |
| `agents/validator.md`, `agents/test-verifier.md`, builders | `maxTurns`/budget note; version bumps |
| `hooks/agent-watch.py` (+ tests), `hooks/agent-launch-gate.sh`, `hooks/agent-budget.sh` | new |
| `docs/agent-budget-guide.md` | new |
| `skills/loop-engine/run-event-contract.md`, `skills/run-feedback/SKILL.md` | new fields and checks |
| `templates/agent-template.md`, `templates/loop-config-schema.yaml`, `CLAUDE.md` | optional frontmatter fields, `workflow.agent-budgets` |
| `install.sh`, `install.ps1`, `sync-*`, `gemini_install.*` | ship hooks and script |
| `VERSION`, `CHANGELOG.md` | 0.19.0 to 0.20.0 |

## 7. Acceptance tests

1. **Replay test (offline, deterministic):** the watchdog run on the real 56-minute transcript flags a stall no later than minute 9 (first unanswered request at 00:15:08 plus the 180 s threshold, so about 3.5 min after the agent's start). The finished researcher transcript produces no warning. Reported output tokens equal 66,847, tool calls 82, API requests 54.
2. **Launch gate:** a launch with `model: opus` and no justification is stripped to the agent's frontmatter defaults and the event is logged.
3. **Cap:** a spec-writer with `maxTurns` set stops with a partial return that can be resumed; a hook-denied 16th read produces the "write the draft now" message.
4. **Re-run of E01-S02 spec-writing under the new defaults:** Sonnet, medium effort, skeleton `03-spec.md` by minute 8, total within the 25 min budget, all Checkpoint 2 sections present, and killing it at minute 10 leaves a usable partial.
5. **Hub checks:** markdownlint (MD001, MD047), frontmatter validation, hook and watchdog unit tests, `run-feedback` checks pass on a fixture event log.

## 8. Risks and decisions for you

1. **Cause of the unanswered requests is unknown.** If S6 shows it was an API-side retry or overload rather than Opus/xhigh behaviour, model routing still helps but is not the whole story; the watchdog stall rule is the safeguard either way.
2. **Frontmatter cannot beat a per-call `model` or `effort` (verified).** The launch gate hook (S4) is the enforcement; the env force flag is the documented fallback.
3. **`Write` carve-out for spec-writer (decided: yes).** `maxTurns` returns partial output, but a user interrupt (the incident) returned nothing, so a state-dir `Write` is still the only way to keep partial work through a manual stop. Your call: add it, or accept that manual stops lose output.
4. **Budgets and `maxTurns` values are provisional** (this run plus a few Sonnet data points). They ship as overridable defaults.
5. **Cross-tool reach.** Hooks, `maxTurns` and transcripts are Claude Code only; other assistants get the written rules.
6. **Scope control:** the Context Mode hook fix (4.4) is outside the hub; I will only note it unless you want it handled.

## 9. Delivery order

1. Phase 0 spikes, then update this plan with findings (small, reversible).
2. Phase 1 as one markdown PR (v0.20.0): fixes the model/effort rule, contract and budgets.
3. Phase 2.1 watchdog with replay tests; then 2.2 and 2.3 as the spikes allow.
4. Phase 3 and 4 once there are a few real runs.
