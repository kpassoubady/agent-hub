# Learning: spec-writer ran 56 minutes and returned no brief (E01-S02)

Date: 2026-12-14. Run: `/feature-factory` one-off, `supervised`, story E01-S02.
State directory (git-excluded): `.claude/feature-factory/save-and-review-unresolved-bank-rows/`.

## What happened

At Step 3 (Spec) of the feature-factory chain, the `spec-writer` agent was started at 00:14:06Z (UTC, 2026-12-15) and was stopped at about 01:10:30Z. It had written nothing: no `03-spec.md`, no partial brief. The run was paused at the user's choice. The repo was never modified; only the state directory holds anything.

For comparison, the `researcher` agent in the same run took about 4 minutes 50 seconds (23:28:17Z to 23:33:07Z) and returned a full report.

## Measured facts (from the agent's own transcript and the run event log)

| Measure | Value |
|---|---|
| Agent wall time | about 56 minutes (00:14:28Z to 01:10:29Z in the transcript) |
| Tool calls | 164: 96 Read, 58 Grep, 10 Glob. No Write or Edit (the agent is read-only by design) |
| Turns | 115 model turns; every one ended in another tool call, none ended in a final answer |
| Output tokens (summed over turns) | about 166,500 |
| Idle gaps between calls over 2 minutes | 12, each 2.6 to 6.6 minutes (about 49 minutes of the 56 in total) |
| Model | Opus, set by the orchestrator in the Agent call |

The agent was still in its exploration phase when stopped. It never reached "write the brief".

## Contributing causes

Facts are marked **(verified)** where I checked them; the rest are my inference.

1. **(verified) The prompt asked for far more than the checkpoint needs.** It required a 10-section brief: summary and AC map, data model, API shapes with status codes and fixed error strings, import-flow changes, a concurrency and crash-gap state machine, frontend changes, a file-level plan tagged by scope, a per-AC test plan with negative cases, a gate-owner plan with a negative control for every gate, and risks and open questions.
2. **(verified) The prompt told the agent to re-verify the researcher's work.** "Verify its file:line claims against the code before relying on them" sent the agent back through code the researcher had already mapped in under 5 minutes. It also listed about 30 source and test files to read first.
3. **(verified) No cap on exploration.** The prompt set no limit on reads, no time budget, and no instruction to start writing after a fixed amount of reading. 164 reads and greps was the result.
4. **(verified) Model choice was not justified.** I set the model to Opus. The user's rule `model-selection-strategy.md` makes Sonnet the default and reserves Opus for architectural decisions, security analysis, and recovery after failed attempts. None of those applied to a first attempt. (Whether Sonnet would have been faster is untested.)
5. **(inference) Long reasoning between tool calls.** The 12 gaps of several minutes each, together with about 166k output tokens across 115 turns, point to extended thinking before each call. I did not read the thinking content, so this is a reading of the timing, not a confirmed cause.
6. **(inference) The design problem is genuinely hard.** D1 has no real transactions, so the assign/dismiss state machine needs a claim-first guarded update and a documented crash gap. The brief also had to satisfy a long list of privacy and idempotency constraints. This probably added reasoning time, but it does not explain 164 exploratory calls on its own.
7. **(verified) The agent is read-only and returns its output only at the end.** `spec-writer` has Read, Grep and Glob only, so it cannot save partial progress. When it was stopped, nothing was recoverable. The orchestrator had no progress signal besides "still running".

## Why it was not caught earlier

- The orchestrator waited for the completion notification and did not check the agent's transcript while it ran.
- The 56 minutes also included no human wait: the human checkpoint (Checkpoint 1) had finished at 00:14:06Z, before the agent started.
- Small process note: the first six events in `run-events.jsonl` share one timestamp (23:28:17Z) because the log was created after config and preflight had already run; those two stages are marked "logged late". Event 15 (`agent_started`) was also appended before event 16 (`stage_started`), the reverse of the intended order. Neither affected the delay.

## Questions worth researching

- Does feature-factory need a per-agent time or tool-call budget, and a rule that read-only agents must start writing their answer after N reads?
- Should the orchestrator poll the agent's transcript (tool-call count, last-activity time) and warn the user after, say, 10 minutes with no output?
- Should spec-writer be given a Write tool (or the brief be written in stages) so partial progress is saved?
- Should the researcher's report be marked as trusted input, so later agents spot-check at most a few citations instead of re-verifying all of it?
- Is a 10-section brief the right size for every `standard` story, or should the required sections depend on tier and on what the checkpoint approves?
- Does the model choice change the duration? An A/B on Sonnet versus Opus for the same brief would show it.

## Candidate mitigations (not applied)

- Narrow the brief to what Checkpoint 2 needs: data model, API shapes, file list with scope tags and the exact out-of-scope paths, and the gate-owner plan. Move per-AC test detail to test-verifier.
- State "treat 01-research.md as accurate; spot-check at most 5 claims."
- Cap exploration (for example, at most 25 reads) and ask for the draft first, with gaps listed as open questions.
- Use Sonnet unless a decision is genuinely architectural.
- Have the orchestrator write the brief itself when the research is already detailed, and use the spec-writer only for review.

## State at the time of writing

Approved and saved: story with clarifications C1 to C3 (`02-story.md`), `01-research.md`, `00-config-resolved.md`, `00-preflight.md`, `00-approvals.md`. Not started: the brief (`03-spec.md`), the build, and verification. No scope changes were made to `.agenthub-config.yaml`; `scripts/` still needs a decision at Checkpoint 2.
