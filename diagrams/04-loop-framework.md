# The Loop Framework

The generic loop lifecycle that powers iterative work across the hub. Any skill that needs retry logic, verification gates, or goal-directed iteration follows this protocol.

> **v0.3.0** — introduced as a first-class building block alongside the factory chain and drift loop.

> **v0.12.0** — the loop log (then `loop-state.jsonl`, now legacy) became append-only-at-transition: each entry is written the moment that iteration's VERIFY result is known, not batched at the end of the run.

> **v0.18.0** — loop phases are events in the run's shared `run-events.jsonl` ([Run Event Contract](../skills/loop-engine/run-event-contract.md)); older `loop-state.jsonl` files are read-only legacy input. See "State persistence" below.

```mermaid
flowchart TD
    Goal["Goal + Success Criteria\n(from calling skill)"]
    Goal --> D["Phase 1 — DISCOVER\nread goal · prior state · learning"]

    D --> P["Phase 2 — PLAN\ndecide single next action"]
    P --> E["Phase 3 — EXECUTE\nagent performs the work"]
    E --> V{"Phase 4 — VERIFY\ngate: test · agent · rubric"}

    V ==>|"PASS\n(all criteria met)"| Conv["CONVERGED\nstop · report success"]
    V -->|"FAIL\n(criteria failed)"| Decide{"Phase 5 — ITERATE\ncheck mode + limits"}

    Decide -->|"mode: autonomous\nunder limit"| Esc["Escalate context\n(narrow → deeper)"]
    Decide -->|"mode: hybrid\nfailure"| Pause1["PAUSED_FOR_HUMAN\npresent failure · ask"]
    Decide -->|"mode: checkpointed"| Pause2["PAUSED_FOR_HUMAN\npresent result · ask"]
    Decide -->|"at max-iterations"| Limit["STOPPED_AT_LIMIT\nreport · recommend"]

    Esc --> P
    Pause1 -.->|"user: continue"| Esc
    Pause1 -.->|"user: stop"| Limit
    Pause2 -.->|"user: continue"| P
    Pause2 -.->|"user: stop"| Limit

    State[("run-events.jsonl\nloop-phase events")] -.-> D
    E -.-> State
    V -.-> State

    Learn[("learning/\npatterns · failures")] -.-> D
    Conv -.-> Learn
    Limit -.-> Learn

    style Goal fill:#f5f5f5,stroke:#666,color:#000
    style D fill:#e1f5ff,stroke:#0366d6,color:#000
    style P fill:#e1f5ff,stroke:#0366d6,color:#000
    style E fill:#e1f5ff,stroke:#0366d6,color:#000
    style V fill:#fff3cd,stroke:#d4a017,color:#000
    style Decide fill:#fff3cd,stroke:#d4a017,color:#000
    style Conv fill:#d4edda,stroke:#28a745,color:#000
    style Limit fill:#f8d7da,stroke:#dc3545,color:#000
    style Pause1 fill:#fff3cd,stroke:#d4a017,color:#000
    style Pause2 fill:#fff3cd,stroke:#d4a017,color:#000
    style Esc fill:#e1f5ff,stroke:#0366d6,color:#000
    style State fill:#f0e6ff,stroke:#7c3aed,color:#000
    style Learn fill:#f0e6ff,stroke:#7c3aed,color:#000
```

## The five phases

| Phase | What happens | Who does it |
|---|---|---|
| **DISCOVER** | Read the goal, prior state, and learning directory | Loop engine |
| **PLAN** | Decide the single next action | Calling skill's agent |
| **EXECUTE** | Perform the work | Calling skill's agent |
| **VERIFY** | Check against success criteria (the gate) | Verifier (test / agent / rubric) |
| **ITERATE** | Decide: done, retry with escalation, or stop at limit | Loop engine |

## Three operating modes

| Mode | When it pauses | Best for |
|---|---|---|
| `autonomous` | Only at limit | Fully automated loops with hard gates (test suites, linters) |
| `checkpointed` | Every iteration | High-stakes work where every change needs human approval |
| `hybrid` (default) | On failure or limit | Most real-world loops — fly when things work, stop when they don't |

## Escalating context

Each retry gets a progressively narrower, deeper view so the same mistake is not repeated:

```mermaid
flowchart LR
    A1["Attempt 1\nfull context"]
    A2["Attempt 2\nnarrow: failure + changes + summary"]
    A3["Attempt 3\ndeep: prior context + traces + root cause"]
    A4["Attempt 4+\nSTOP — problem is upstream"]

    A1 -->|FAIL| A2
    A2 -->|FAIL| A3
    A3 -->|FAIL| A4

    style A1 fill:#e1f5ff,stroke:#0366d6,color:#000
    style A2 fill:#fff3cd,stroke:#d4a017,color:#000
    style A3 fill:#f8d7da,stroke:#dc3545,color:#000
    style A4 fill:#f5f5f5,stroke:#999,color:#000
```

## State persistence

Every phase start and completion is appended as one JSON line to the run's shared `run-events.jsonl`, written **at the transition**, not batched at the end of the run. A VERIFY completion records each criterion's outcome and, separately, the loop decision:

```jsonl
{"schema_version":"1.0.0","run_id":"example-feature","seq":12,"timestamp":"2026-12-12T12:10:00Z","event_type":"loop_phase_completed","stage":"test-verification","actor":"orchestrator","loop_point":"test-verification","phase":"VERIFY","iteration":1,"phase_status":"COMPLETED","verification_outcome":"FAIL","loop_decision":"ITERATING","criteria_outcomes":[{"criterion_id":"C1","outcome":"PASS"},{"criterion_id":"C2","outcome":"FAIL"},{"criterion_id":"C3","outcome":"FAIL"}]}
{"schema_version":"1.0.0","run_id":"example-feature","seq":20,"timestamp":"2026-12-12T12:24:00Z","event_type":"loop_phase_completed","stage":"test-verification","actor":"orchestrator","loop_point":"test-verification","phase":"VERIFY","iteration":2,"phase_status":"COMPLETED","verification_outcome":"PARTIAL","loop_decision":"ITERATING","criteria_outcomes":[{"criterion_id":"C1","outcome":"PASS"},{"criterion_id":"C2","outcome":"PASS"},{"criterion_id":"C3","outcome":"PARTIAL"}]}
{"schema_version":"1.0.0","run_id":"example-feature","seq":28,"timestamp":"2026-12-12T12:37:00Z","event_type":"loop_phase_completed","stage":"test-verification","actor":"orchestrator","loop_point":"test-verification","phase":"VERIFY","iteration":3,"phase_status":"COMPLETED","verification_outcome":"PASS","loop_decision":"CONVERGED","criteria_outcomes":[{"criterion_id":"C1","outcome":"PASS"},{"criterion_id":"C2","outcome":"PASS"},{"criterion_id":"C3","outcome":"PASS"}]}
```

Append-only-at-transition is what makes **resume** actually work: a real run once had six iterations — spec approval, reconciliation, three test-verification rounds, a coverage fix — sharing one timestamp, because the file was written retroactively after the fact. A crash mid-run would have left zero record that any of it happened. `seq`, not the timestamp, orders events, and one shared timestamp can be clock resolution; but VERIFY completions from different iterations of the same loop point sharing a timestamp are the pattern a post-hoc write leaves, and run-feedback reports their count. Done correctly, this also enables **learning** (each iteration sees what failed before) and **reporting** (calling skill shows iteration history at its checkpoint). Older `loop-state.jsonl` files are legacy input: read them on resume, never rewrite them.

## Cost awareness

Loops compound cost. The engine warns when:
- 3+ iterations with no new criteria met (spinning)
- Context growing >50% per iteration (compounding)

The key metric: **cost per accepted change**, not tokens spent or loops run.

## How the feature-factory uses this

The [feature-factory](../skills/feature-factory/SKILL.md) invokes the loop-engine protocol at 6 points:

| Loop point | Verifier | Max | Mode |
|---|---|---|---|
| Trivial-tier accept/escalate checkpoint | Human approval (binary choice) | 1 | checkpointed |
| Story checkpoint revisions | Human approval | 3 | checkpointed |
| Spec checkpoint revisions | Human approval | 3 | checkpointed |
| Backend ↔ frontend handoff / contract-check | Frontend-builder feedback, or contract-check gate | 3 | hybrid |
| Test failure → builder fix | Test-verifier re-run (PARTIAL treated as FAIL unless its only gap is an unavailable environment) | 3 per criterion | autonomous |
| Validator critical → builder fix | Validator re-run | 3 | autonomous |

See [01-factory-chain.md](01-factory-chain.md) for the full chain diagram with loop-back arrows.
