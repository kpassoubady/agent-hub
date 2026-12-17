# Feature-factory guardrails — preventing another 56-minute no-output run

Context: E01-S02 spec-writer, 2026-12-14. It ran 56 minutes on Opus, explored
instead of writing, and returned nothing because it was read-only and
end-loaded. The fixes below are ordered: P0 before the next story, P1 next,
P2 when convenient. The principle throughout: **budgets and write-first rules
must be enforced by the system, not just requested in a prompt.** A prompt cap
is advice a model can drift past; a hook, a watchdog, and a writable draft
file are not.

## P0 — before the next run

### 1. Launch contract + preflight lint (no contract, no launch)
Every agent launch must declare, and the orchestrator must validate and log:

```yaml
agent: spec-writer
model: sonnet            # opus requires justification below
model_justification: null  # required if opus: architecture | security | recovery
budget_minutes: 15
max_read_calls: 15       # Read+Grep+Glob combined
first_artifact_by_minute: 5
output_path: .claude/feature-factory/<run>/03-spec.md
trusted_inputs: [01-research.md, 02-story.md]  # do not re-verify wholesale
required_sections: [data-model, api-shapes, file-list, out-of-scope, gate-owners]
forbidden: [re-verify-all-citations, read-files-outside-trusted-list]
```

Preflight rejects the launch if: model is Opus without a justification
category, required sections exceed what the next checkpoint approves, the
read list is longer than the cap, or there is no writable output path.

### 2. Write-first, incremental artifact
- Spec-writer gets a Write tool **scoped to the run state directory only**
  (enforce the path in a hook; deny writes elsewhere).
- It must write a complete skeleton draft — all required sections, gaps marked
  `OPEN:` — within 5 minutes or 8 read calls, whichever comes first.
- Then it refines in place. A stopped run always leaves a usable partial brief.
- Alternative if Write stays forbidden: the orchestrator drafts the brief from
  the research itself and spec-writer only reviews it. Never again
  "read-only agent, output only at the end."

### 3. Hard exploration cap, enforced by hook
- A PreToolUse hook counts Read/Grep/Glob per agent run (counter file in the
  state directory, keyed by session/agent id). Past the cap it denies further
  reads with: "Exploration budget exhausted. Write the draft now; list gaps
  as open questions."
- Write/Edit to the output path is always allowed.
- If the hook cannot identify the calling agent, fall back to the watchdog
  (item 4) counting unique `tool_use` ids in the transcript.

### 4. Orchestrator watchdog with escalation ladder
While any agent runs, the orchestrator polls every 60–120 seconds:
transcript last-activity time, unique tool-call count, whether the output
artifact exists and its size. It must not simply wait for the completion
notification.

| Trigger | Action |
|---|---|
| 5 min, no draft artifact | Steer if possible ("stop exploring, write now"); else warn user |
| Read calls > cap | Stop exploration; require draft from current knowledge |
| 10 min, no artifact | Notify user with elapsed time, tool count, last activity; offer continue/stop |
| Budget (15 min) reached | Hard stop, salvage partial artifact + transcript summary, report |
| No transcript activity > 3 min | Flag possible stall/queueing; notify user |

Verify whether a running subagent can be steered mid-run in your Claude Code
version; if not, the watchdog still alerts and kills — which alone would have
saved ~45 minutes here.

### 5. Model routing gate
- Sonnet is the default for every factory agent. Opus requires a logged
  justification: architectural decision, security analysis, or recovery after
  a failed attempt.
- Even then, don't give Opus the whole brief. Decompose: Sonnet drafts;
  Opus reviews only the genuinely hard decision (here: the D1 claim-first /
  crash-gap state machine) as a separate, narrow, timeboxed question.
- Remove any `model: opus` pin from agent definitions so the orchestrator's
  routing rule is the single source of truth.

## P1 — next iteration

### 6. Trusted-research contract (kill duplicate work structurally)
- `01-research.md` gets a fixed schema: claims table with file:line evidence,
  confidence per claim, files-to-touch list, explicit do-not-read list, and
  open questions.
- Downstream agents treat it as accurate and may spot-check **at most 5
  claims**, chosen from low-confidence rows. Re-verifying everything is a
  forbidden instruction, checked in the preflight lint.
- The orchestrator passes the already-read file list downstream and flags
  overlap if a later agent re-reads mapped files beyond the spot-check budget.

### 7. Brief size by tier and checkpoint, not one template
- `standard` story: only the sections the checkpoint approves (for Checkpoint
  2: data model, API shapes, file list with scope tags, exact out-of-scope
  paths, gate-owner plan).
- Per-AC test detail belongs to test-verifier; risks/open-questions only when
  they change a checkpoint decision.
- `complex`/security tier may add sections (state machine, threat notes) —
  each added section must name the decision it informs.

### 8. Budgets per agent and tier (calibrate from run data)
Starting points, to be tuned from `run-events.jsonl` actuals:

| Agent | Time | Read calls | First artifact |
|---|---|---|---|
| researcher | 10 min | 80 | report at end is OK if <10 min |
| spec-writer | 15 min | 15 | draft by minute 5 |
| builder (standard) | 30 min | — | first passing test / commit-sized diff |
| validator | 15 min | 25 | findings file by minute 5 |

Escalation at 50% / 80% / 100% of any budget: heartbeat note, user warning,
hard stop with salvage. A timeout with a partial artifact is a normal,
recoverable outcome — generate the resume prompt from saved state instead of
restarting from zero.

### 9. Correct metrics
- Count **unique `tool_use` ids** and distinct API requests. (This run was
  reported as 164 tool calls / 115 turns; the transcript holds 82 tool_use
  records across 54 API requests — duplicated records were double-counted.)
- Log events in real time with correct ordering (`stage_started` before
  `agent_started`); no backfilled "logged late" batches.
- Per agent, record: model + justification, budget vs actual minutes, tool
  calls by type, artifact produced (path/size), stop reason.
- Auto-trigger a short postmortem when an agent exceeds 2× budget or ends
  with no artifact.

## P2 — calibration

### 10. A/B the model choice once, then stop guessing
Run the same capped brief task on Sonnet and Opus; compare time and a simple
quality checklist (sections complete, ACs covered, scope paths exact). Use
the result to set the routing rule and budgets from evidence.

### 11. Heartbeat visibility for the user
Surface a one-line status per running agent (elapsed, tool calls, artifact
yes/no, last activity) at each checkpoint and on request, so "still running"
is never the only signal for 56 minutes.

### 12. Parallelize only independent sections
For complex stories, independent brief sections can be drafted in parallel by
Sonnet agents and merged by the orchestrator — but only with the trusted
research contract in place, otherwise parallelism just duplicates exploration
faster.

## Acceptance test for these guardrails
Re-run E01-S02 spec-writing under the new rules. Pass criteria: Sonnet,
draft `03-spec.md` exists by minute 5, total ≤15 minutes, ≤15 read calls,
all five Checkpoint 2 sections present, and killing it at minute 7 still
leaves a usable partial brief.
