# Batch Mode

Run a roadmap of features on one approval, in resumable segments. After `N` completed features the orchestrator stops cleanly at a feature boundary so the next segment can start in a fresh context window; everything it needs is restored from files, not conversation history.

> **v0.17.0** — segment limit (`--limit N` / `workflow.batch-limit`, default 3), `RESUME.md`, and `carry-forward.md`. Batch mode itself shipped in v0.16.0 together with the autonomy levels.

## Flow

```mermaid
flowchart TD
    Start["/feature-factory --batch roadmap.md<br/>[--autonomy] [--limit N]"]
    Start --> Gate{{"Step 0 — config gate<br/>clean tree? (H6)"}}
    Gate ==>|"dirty tree / invalid config"| Halt["STOP<br/>(hard stop)"]
    Gate ==>|ok| Limit["Resolve N<br/>--limit &gt; workflow.batch-limit &gt; 3<br/>(all / 0 = no cap)"]
    Limit --> State{"batch.md exists?"}
    State -->|no| Parse["Parse roadmap<br/>write batch.md<br/>(# · feature · slug · status)"]
    State -->|yes| Read["Read batch.md +<br/>carry-forward.md<br/>skip done features"]
    Parse --> BCP
    Read --> BCP{{"BATCH CHECKPOINT<br/>features · autonomy · limit<br/>hard stops · git behaviour"}}
    BCP -->|abort| Aborted["no work done"]
    BCP -->|approve| Next{"Next feature<br/>with deps done?"}

    Next -->|"none pending"| Final["Combined hand-off<br/>per-feature table ·<br/>auto-approved decisions ·<br/>scorecard lines"]
    Next -->|yes| Chain["Run feature Steps 1–7<br/>(own state dir,<br/>run-feedback scorecard)"]

    Chain ==>|"hard stop / checkpoint<br/>that needs a human"| Stopped["Mark stopped<br/>ask: resume · skip · abort"]
    Stopped -.->|"resume after fix"| Chain
    Stopped -.->|"skip → dependents blocked"| Next

    Chain -->|done| Commit["Local commit on<br/>batch/&lt;slug&gt;<br/>update batch.md<br/>append carry-forward.md"]
    Commit --> Cap{"done this invocation = N<br/>and features still pending?"}
    Cap -->|no| Next
    Cap -->|yes| Resume["Write RESUME.md<br/>print resume command<br/>STOP (normal, not a hard stop)"]

    Resume -.->|"new session, same command"| Start

    style Start fill:#e1f5ff,stroke:#0366d6,color:#000
    style Gate fill:#fff3cd,stroke:#d4a017,color:#000
    style BCP fill:#fff3cd,stroke:#d4a017,color:#000
    style Halt fill:#f8d7da,stroke:#dc3545,color:#000
    style Stopped fill:#f8d7da,stroke:#dc3545,color:#000
    style Limit fill:#d4edda,stroke:#28a745,color:#000
    style Chain fill:#d4edda,stroke:#28a745,color:#000
    style Commit fill:#d4edda,stroke:#28a745,color:#000
    style Resume fill:#f0e6ff,stroke:#7c3aed,color:#000
    style Final fill:#f0e6ff,stroke:#7c3aed,color:#000
    style Aborted fill:#f5f5f5,stroke:#666,color:#000
```

## What carries a session boundary

| File | Written | Purpose |
|---|---|---|
| `_batch/<slug>/batch.md` | the moment a status changes | Which features are `done` / `pending` / `stopped` / `blocked`, with commit hashes |
| `_batch/<slug>/carry-forward.md` | after each feature's commit | Decisions, exports, response shapes, and accepted gaps later features rely on |
| `_batch/<slug>/RESUME.md` | at a segment stop | The exact command to re-run, the branch to verify, the next feature, and one line per done feature |
| `<feature-slug>/00-approvals.md` | each checkpoint decision | Source of the combined "Auto-approved decisions" section across all segments |

All of these live under `.claude/feature-factory/`, which is gitignored in consuming projects, so a segment stop leaves a clean tree and the next invocation passes the dirty-tree check (H6).

## Segment stop vs. hard stop

| | Segment stop (`--limit`) | Hard stop |
|---|---|---|
| Trigger | `N` features completed this invocation, more pending | Open question, out-of-scope path, exhausted loop limit, `PARTIAL`/`FAIL`/`UNENFORCED` AC, dirty tree |
| Feature status | Last feature `done`; nothing marked `stopped` | Feature marked `stopped` |
| Tree | Clean (just committed) | May hold uncommitted work for the stopped feature |
| Next step | Re-run the same command in a fresh session | Fix, skip, or abort — the orchestrator asks |

The limit never overrides a checkpoint: a feature waiting for a human pauses there regardless of the count. Only features completed in the current invocation count; previously `done`, `skipped`, and `blocked` features do not.

See [docs/autonomy-guide.md §5](../docs/autonomy-guide.md#5-batch-mode--one-approval-for-a-roadmap) for the full protocol.
