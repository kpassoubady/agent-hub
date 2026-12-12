# Run Event Contract

**Contract version:** 1.0.0

This contract is the canonical append-only timeline for a Feature Factory run and for other loop-engine callers that adopt the event log. When `adaptive-engine` wraps the chain, the contract covers the inner `feature-factory-chain` run, whose events land in that run's own `<project>/.claude/feature-factory/<feature-slug>/run-events.jsonl`; this version defines no events for adaptive-engine's own pre-gate or post-gate nodes. It records events when they happen, not a reconstruction from the numbered Markdown artifacts. The Markdown artifacts remain the readable reports; `08-feedback.md` derives its mechanical measurements from this event stream and the final validator report.

## Storage and compatibility

Feature Factory runs append one JSON object per line to:

```text
<project>/.claude/feature-factory/<feature-slug>/run-events.jsonl
```

Other loop-engine callers use `<state-dir>/run-events.jsonl` in their declared run directory and the same envelope/transition rules.

The orchestrator owns run, stage, agent, checkpoint, and handoff events. The loop engine owns loop-phase events. Both use the same file and the same sequence, and the orchestrator (the session running the calling skill and its loop-engine protocol) is the file's only writer; spawned agents never append to it. Append an event immediately after the transition occurs, using the current UTC time; do not buffer events for the handoff, backdate them, or rewrite earlier lines. `seq` is the ordering authority if two events share a timestamp.

**Parallel nodes.** When a graph-engine fan-out runs nodes concurrently, the nodes do not append to the file, because concurrent appends would race on `seq`. Each parallel node records its loop-phase events with timestamps sampled at each transition and returns them with its result. The orchestrator appends them in the node's order, assigning the next `seq` values, as soon as that node returns. A relayed event keeps the node's own timestamp, so across concurrent nodes `seq` order need not match timestamp order. This is the only permitted delayed append: the timestamp still records the real transition, and nothing is reconstructed from artifacts.

The common envelope is:

```json
{
  "schema_version": "1.0.0",
  "run_id": "feature-slug",
  "seq": 1,
  "timestamp": "2026-12-12T12:00:00Z",
  "event_type": "stage_started",
  "stage": "research",
  "actor": "orchestrator"
}
```

Every event has these envelope fields. `run_id` is the state-directory slug; `seq` is a positive integer that increases by one within that run; `timestamp` is an ISO-8601 UTC timestamp. `stage` uses the stable identifiers below. Add event-specific fields without changing the meaning of envelope fields.

Do not delete, migrate, normalize, or overwrite `loop-state.jsonl` or other historical artifacts. They are legacy input. When resuming a run that has no `run-events.jsonl`, read the old artifacts as available for resume, create a new event stream for transitions from that point forward, and mark its `history_coverage` as `forward_only`. Do not fabricate earlier events from file presence or claim a complete duration. Missing, malformed, and unknown-version logs are reported as `legacy`, `partial`, or `unavailable` by run-feedback; they do not invalidate or reject an old run.

## Event types

| `event_type` | Required event-specific fields | Meaning |
|---|---|---|
| `run_started` | `execution_mode` (`one_off` or `batch`), `history_coverage: complete` | First real transition into a fresh run. |
| `run_resumed` | `history_coverage` (`complete` or `forward_only`) | A session resumes an existing state directory. |
| `run_metadata_recorded` | `project_shape`, `tier`, `execution_mode` | Records dimensions once known; use `unknown` only when the source cannot establish a value. |
| `stage_started` | — | A Feature Factory stage actually begins. |
| `stage_completed` | `stage_status` | A stage ends with `COMPLETED`, `SKIPPED`, `BLOCKED`, `FAILED`, or `STOPPED`. |
| `agent_started` | `agent_name`, `invocation_id` | The orchestrator starts an agent invocation. |
| `agent_completed` | `agent_name`, `invocation_id`, `invocation_status` | The invocation returns (`COMPLETED`) or fails (`FAILED`). |
| `checkpoint_wait_started` | `checkpoint_id` | A human-facing checkpoint is presented and is now waiting. |
| `checkpoint_resolved` | `checkpoint_id`, `resolution` | A checkpoint resolves as `approved`, `changes_requested`, `rejected`, `auto_approved`, or `accepted_with_gaps`. For `accepted_with_gaps`, also list `accepted_gap_criteria`. Auto-approval has no wait-start event. |
| `loop_phase_started` | `loop_point`, `phase`, `iteration` | A loop phase begins. `phase` is `DISCOVER`, `PLAN`, `EXECUTE`, `VERIFY`, or `ITERATE`; `iteration` is scoped to that loop point. |
| `loop_phase_completed` | `loop_point`, `phase`, `iteration`, `phase_status` (`COMPLETED`, `FAILED`, or `STOPPED`) | A loop phase ends. On `VERIFY`, also record `verification_outcome`, `loop_decision`, and `criteria_outcomes`. |
| `verification_started` | `verification_id` | A defined verification pass begins, before its first gate or agent runs. Its `verification_completed` carries the same `verification_id`; each re-run is a new pass with a new ID. |
| `verification_completed` | `verification_id`, `verification_outcome`, `criteria_outcomes`, `report_ref` | A verification pass ends. `report_ref` is the artifact holding that pass's report (a path with optional anchor, such as `07-validator.md`), or `invocation:<invocation_id>` when the report was returned to the orchestrator without being saved. The final `verification_completed` event is the handoff's structured acceptance snapshot. |
| `handoff_prepared` | `final_disposition`, `final_verification_seq` | The final validator snapshot is complete and the run has reached PR-ready or an explicit not-ready handoff; emitted before the run-feedback scorecard. |
| `run_completed` | `final_disposition`, `final_verification_seq` (sequence or `null` if verification never ran) | The orchestration reaches its handoff or terminal stop. Do not emit this while a stage, agent invocation, or human wait is still active. Deferred acceptance work may remain in the final snapshot with `NOT_READY`. |

`stage` uses a stable kebab-case identifier. Feature Factory uses `run`, `config`, `preflight`, `research`, `complexity`, `story`, `spec`, `build`, `test-verification`, `validation`, `feedback`, `handoff`, and `batch-control`; a generic loop-only caller uses `loop`. Other callers document their own stable stage IDs. Run-level events (`run_started`, `run_resumed`, `run_metadata_recorded`, `run_completed`) use `stage: run`, which has no start or completion events of its own. `handoff_prepared` uses `stage: validation` and is appended after the final `verification_completed` and before validation's `stage_completed`. `batch-control` appears only in a batch log (see [Batch runs](#batch-runs)). For loop events, `stage` names the owning stage and `loop_point` identifies the specific retry/checkpoint loop (for example, `spec-checkpoint` or `test-verification`). Skipped stages use `stage_completed` with `stage_status: SKIPPED` and a short `reason`; do not emit a start event for work that did not start.

`actor` is `orchestrator`, `agent`, or `human`; agent events also name the agent in `agent_name`. `invocation_id` distinguishes retries and parallel builder invocations. It is not a claim about CPU time.

## Batch runs

Feature Factory batch mode keeps one more log per batch, at `<project>/.claude/feature-factory/_batch/<batch-slug>/run-events.jsonl`, with `run_id` set to the batch slug and a `seq` independent of every feature's log. Each invocation appends `run_started` (first invocation, `execution_mode: batch`) or `run_resumed` (later segments), then one `batch-control` stage:

- `stage_started` when the invocation begins.
- `checkpoint_wait_started` / `checkpoint_resolved` around the batch checkpoint (`checkpoint_id: batch`; approve, edit the list, and abort resolve as `approved`, `changes_requested`, and `rejected`).
- The same pair around any hard-stop pause (`checkpoint_id: batch-hard-stop`), resolved `approved` to resume or skip (name which in `reason`) or `rejected` to abort.
- `stage_completed` when the invocation ends: `COMPLETED` at the combined hand-off, or `STOPPED` with `reason: segment-limit` at a `--limit` stop, or with the user's reason on abort.

The batch log has no agent, loop, verification, `handoff_prepared`, or `run_completed` events. Dispositions and acceptance outcomes live in each feature's own log, which records `execution_mode: batch` and never uses the `batch-control` stage.

## Outcomes and evidence

Keep these acceptance-criterion outcomes distinct:

- `PASS`
- `PARTIAL`
- `FAIL`
- `UNCOVERED`
- `PENDING`
- `NOT_APPLICABLE`

Each `criteria_outcomes` entry has exactly one criterion ID and one outcome. A final `verification_completed` snapshot contains every in-scope criterion exactly once and enough evidence to explain its outcome:

- `PASS` and `FAIL` require at least one evidence item with a result and reference.
- `PARTIAL` requires the passing evidence plus the incomplete sub-check, pending check, or unenforced gate and its owner.
- `PENDING` requires the exact check that has not run and its owner.
- `UNCOVERED` and `NOT_APPLICABLE` require a reason.

An interim loop VERIFY event may carry only criterion IDs and outcomes for retry tracking. A `verification_outcome` is `PASS`, `PARTIAL`, `FAIL`, `UNCOVERED`, or `PENDING`; `loop_decision` separately uses `CONVERGED`, `ITERATING`, `PAUSED_FOR_HUMAN`, or `STOPPED_AT_LIMIT`. A human accepting a gap does not change an outcome: retain `PARTIAL` or `PENDING`, record `accepted_with_gaps` on the checkpoint, and list the affected criterion IDs. Failed verification remains `FAIL`.

Example `criteria_outcomes` entry:

```json
{
  "criterion_id": "AC2",
  "outcome": "PARTIAL",
  "evidence": [
    {
      "ref": "07-validator.md#AC2",
      "source": "mock",
      "result": "PASS"
    },
    {
      "ref": "07-validator.md#AC2-live-check",
      "source": "live_integration",
      "result": "PENDING"
    }
  ],
  "pending_check": "Run the provider-backed request against the configured integration.",
  "owner": "orchestrator"
}
```

Use these evidence `source` values: `mock`, `local_infrastructure`, `platform_preview`, `live_integration`, `static_analysis`, and `manual_review`. Each evidence item also has a sanitized reference and a result (`PASS`, `FAIL`, `PENDING`, `NOT_RUN`, or `UNENFORCED`). A test suite skipped because the change is outside its mapped scope is recorded as `NOT_RUN`, never `PASS`. Evidence carried forward from an earlier verification pass of the same run keeps that pass's `result` and adds an optional `carried_from` field set to the earlier pass's `verification_id`; the readable report labels the item `CARRIED_FORWARD_SAME_RUN`. Carry evidence forward only when the verifier names its test and code dependencies and states why the current diff cannot affect them; evidence from a different run is never carried forward and is reported as `reused`. Evidence from a mock does not verify a live integration. If an external environment is missing, record the exact pending check and owner; use `PENDING` when no relevant verification ran and `PARTIAL` when some sub-checks passed but the required environment-dependent check remains pending. Never put secret values, tokens, credentials, or raw secret-bearing environment output in event data or Markdown reports.

Feature Factory final dispositions are `PR_READY`, `HANDOFF_WITH_ACCEPTED_GAPS`, `NOT_READY`, and `STOPPED`. `PR_READY` requires every in-scope criterion to be `PASS` or `NOT_APPLICABLE` (with its reason) and required gates to be enforced. `HANDOFF_WITH_ACCEPTED_GAPS` requires an explicit human `accepted_with_gaps` resolution; it does not rewrite criterion outcomes. `NOT_READY` preserves unresolved or failed work, including a `PENDING` external check, or a `PARTIAL` whose only gap is such a check, that did not block unrelated local work. `STOPPED` is an intentional terminal stop. A generic loop-only caller uses `CONVERGED`, `STOPPED_AT_LIMIT`, or `STOPPED` as its final disposition; an active human wait remains represented by `loop_decision: PAUSED_FOR_HUMAN` without a `run_completed` event.

The final `07-validator.md` keeps one inspectable row per criterion and includes the same outcome, evidence references, source categories, and pending owner as the final `verification_completed` event. It is the readable projection, not a second independently maintained verdict. If the validator changes an outcome, append the new `verification_completed` event and make the report reflect that event. Both `handoff_prepared` and `run_completed` point `final_verification_seq` at that event.

## Timing and attribution

Record `stage_started` / `stage_completed` at actual stage boundaries, `agent_started` / `agent_completed` at invocation boundaries, `verification_started` / `verification_completed` around each verification pass, and checkpoint wait/resolution events around actual human waits. Do not infer event times from artifact modification times.

Run-feedback derives:

- Time-to-PR-ready/handoff from `run_started` to `handoff_prepared`; if either endpoint is missing, report it unavailable rather than estimating. A later `run_completed` may additionally provide total orchestration elapsed time.
- Human wait time from matched checkpoint events; an unresolved wait is pending, not zero.
- Agent invocation elapsed time from matching invocation events. Sum it separately from human wait and note that parallel invocations may overlap; it is elapsed wall time, not CPU time.
- Stage and verification durations from their matched start/end events.
- Retry counts by loop point and owning stage from iteration numbers, not from the number of log lines.

Report the run's `tier`, `project_shape`, and `execution_mode` with the measurements. Do not compare or pool unlike dimensions as if they were equivalent. A one-run handoff is sample size `n=1`; do not imply a longitudinal baseline from it.

Run-feedback is invoked after `handoff_prepared` but before `run_completed`. In that live scorecard, the open `feedback` stage and current `run-feedback-analyzer` invocation are expected in-progress records, not malformed log entries; report their durations as in progress. `run_completed` is appended after the handoff summary is presented.

## Append example

```jsonl
{"schema_version":"1.0.0","run_id":"add-provider-check","seq":1,"timestamp":"2026-12-12T12:00:00Z","event_type":"run_started","stage":"run","actor":"orchestrator","execution_mode":"one_off","history_coverage":"complete"}
{"schema_version":"1.0.0","run_id":"add-provider-check","seq":2,"timestamp":"2026-12-12T12:00:02Z","event_type":"stage_started","stage":"spec","actor":"orchestrator"}
{"schema_version":"1.0.0","run_id":"add-provider-check","seq":3,"timestamp":"2026-12-12T12:00:30Z","event_type":"checkpoint_wait_started","stage":"spec","actor":"orchestrator","checkpoint_id":"spec"}
{"schema_version":"1.0.0","run_id":"add-provider-check","seq":4,"timestamp":"2026-12-12T12:08:30Z","event_type":"checkpoint_resolved","stage":"spec","actor":"human","checkpoint_id":"spec","resolution":"approved"}
```

## Validation and failure handling

Consumers may check required envelope fields, sequence continuity, event-specific fields, start/end pairing, known enum values, and one outcome per criterion in a final validation snapshot. They may also count two retroactive-write signals and report them without rejecting the run: loop `VERIFY` completions from different iterations of the same `loop_point` that share one timestamp, and `agent_started` / `agent_completed` pairs with zero elapsed time. One shared timestamp can be clock resolution; a cluster across iterations is the pattern a post-hoc write leaves. This repository has no established run-artifact test harness, so this increment defines the checks and regression cases but does not add a standalone checker. A malformed or unsupported historical log is classified as legacy/unavailable; report the limitation and continue with facts that remain parseable. Never silently repair the log.
