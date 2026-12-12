# Run Feedback

Mechanical, never self-graded: a completed run's own artifacts feed a fixed check table, which fans into a per-run scorecard shown inline at the checkpoint, and zero or more hub-change proposals filed to an inbox nobody has to remember to open.

> **v0.13.0** — introduced alongside the `run-feedback` skill and `run-feedback-analyzer` agent (item 8 of the run retrospective's recommended sequence). It stopped at the producer side; the inbox consumer came later.

> **v0.15.0** — the `hub-improve` skill and `hub-improve-analyzer` agent shipped as the inbox consumer. The diagram now draws it as built: invoked by the hub maintainer, never part of a project's automatic run, and applying a hub-file edit only after a human approves that specific candidate.

## Flow

```mermaid
flowchart TD
    T1["feature-factory Step 7\n(before Checkpoint 3)"]
    T2["adaptive-engine Phase 3\n(before Checkpoint 2,\nonly if a validator node ran)"]
    T3["standalone\n/run-feedback &lt;state-dir&gt;"]

    T1 --> Artifacts
    T2 --> Artifacts
    T3 --> Artifacts

    Artifacts["Run's own artifacts\n07-validator.md · run-events.jsonl\nbuilder summaries · git diff/log"]
    Artifacts --> Checks["run-feedback-analyzer\nmechanical checks only\n(grep / count / timestamp diff / diff\nnever a score)"]

    Checks --> PartA["Part A — scorecard\n~600-word cap\none row per check"]
    Checks --> PartB["Part B — hub change proposals\nF-00N, each with a\nmandatory Counter-argument"]

    PartA ==>|"shown inline"| Checkpoint["Checkpoint 3 / Checkpoint 2\nhand-off summary"]

    PartB --> HubLocal{"Hub root\ndiscoverable locally?"}
    HubLocal -->|yes| Inbox[("llm-context/feedback/inbox/\n&lt;project&gt;-&lt;slug&gt;-&lt;date&gt;.md")]
    HubLocal -->|no| CopyCmd["Print fallback:\nfile path + copy command"]

    T4["hub maintainer\n/hub-improve\n(standalone, not per run)"]
    T4 --> HubImprove
    Inbox --> HubImprove["hub-improve-analyzer\ncluster by target file,\nrecompute recurrence:\n≥2 runs, or 1 high run\nwith re-verified evidence\n→ hub-improve-report.md"]
    HubImprove --> Decide{"Human decides\none candidate at a time"}
    Decide -->|apply| HubFiles[("agents/#42;.md · skills/#42;/SKILL.md\nedit + version bump + CHANGELOG\ninbox files → inbox/applied/")]
    Decide -->|reject| Rejected[("inbox files →\ninbox/rejected/")]
    Decide -.->|"defer: files stay\nin the inbox"| Inbox

    style T1 fill:#e1f5ff,stroke:#0366d6,color:#000
    style T2 fill:#e1f5ff,stroke:#0366d6,color:#000
    style T3 fill:#e1f5ff,stroke:#0366d6,color:#000
    style Artifacts fill:#f5f5f5,stroke:#666,color:#000
    style Checks fill:#d4edda,stroke:#28a745,color:#000
    style PartA fill:#d4edda,stroke:#28a745,color:#000
    style PartB fill:#d4edda,stroke:#28a745,color:#000
    style Checkpoint fill:#fff3cd,stroke:#d4a017,color:#000
    style HubLocal fill:#fff3cd,stroke:#d4a017,color:#000
    style Inbox fill:#f0e6ff,stroke:#7c3aed,color:#000
    style CopyCmd fill:#f5f5f5,stroke:#666,color:#000
    style T4 fill:#e1f5ff,stroke:#0366d6,color:#000
    style HubImprove fill:#d4edda,stroke:#28a745,color:#000
    style Decide fill:#fff3cd,stroke:#d4a017,color:#000
    style HubFiles fill:#f0e6ff,stroke:#7c3aed,color:#000
    style Rejected fill:#f5f5f5,stroke:#666,color:#000
```

The lower half is `hub-improve` (shipped in `v0.15.0`), and it never runs inside a project's chain. The hub maintainer invokes `/hub-improve` against whatever the inbox has accumulated across runs. `hub-improve-analyzer` recomputes recurrence itself and writes `llm-context/feedback/hub-improve-report.md`, but never edits a hub file. A human then applies, rejects, or defers each candidate individually: only an approved candidate touches an `agents/*.md` or `skills/*/SKILL.md` file, rejected entries move to `inbox/rejected/` so they can't resurface as new, and deferred entries stay in the inbox to pair with a future run. Nothing auto-edits a hub file under any condition.

## Why mechanical only

Every box under "mechanical checks" reduces to a `grep`, a count, a timestamp difference, or a diff — never a self-assessed quality score. This is the same rule `loop-engine` enforces for its own verifiers (the agent that did the work is too generous grading its own output), applied one layer up: `run-feedback` never lets the chain's own agents vouch for each other's work through a new file. See [docs/run-feedback-guide.md](../docs/run-feedback-guide.md) for the full check table and the reasoning.

## Two triggers, one skip condition

| Trigger | Gate |
|---|---|
| `feature-factory` Step 7 | Always runs, immediately before Checkpoint 3 |
| `adaptive-engine` Phase 3 | Runs only if the graph included a validator node — several checks read `07-validator.md`'s coverage report and have nothing to check without one |
| Standalone `/run-feedback <state-dir>` | Requires `07-validator.md` (or the graph-engine equivalent) already present |

## See also

- [docs/run-feedback-guide.md](../docs/run-feedback-guide.md) — full guide: the problem it solves, the check table explained, the output contract, and how `hub-improve` consumes the inbox
- [agents/run-feedback-analyzer.md](../agents/run-feedback-analyzer.md) — the agent
- [skills/run-feedback/SKILL.md](../skills/run-feedback/SKILL.md) — the orchestrating skill
- [skills/hub-improve/SKILL.md](../skills/hub-improve/SKILL.md) — the inbox consumer, invoked by the hub maintainer
- [agents/hub-improve-analyzer.md](../agents/hub-improve-analyzer.md) — clusters inbox entries and drafts candidates; never edits hub files
- [01-factory-chain.md](01-factory-chain.md) — Step 7's hand-off, where this folds in for `feature-factory`
