# Seven-day subagent scan (2026-12-08 to 2026-12-15)

Method: a local, read-only scan (script kept outside the hub) reads every transcript under `~/.claude/projects/*/*/subagents/` and `~/.claude/projects/*/*.jsonl` modified in the last 7 days. Content-free: timestamps, ids, tool names, model, effort, deduplicated usage. Tool calls counted once by `tool_use` id. "Unanswered request" = an `api-request` row with no assistant response before the next request.

Scope: 143 subagent runs and 25 main sessions, two projects (tenant-hub, InvoiceGen). Both are the same user's machine, so this is one user's workload, not a general sample.

## Findings

1. **The stall is an Opus/xhigh phenomenon in this data.** Unanswered requests of 2+ minutes appear in 2 of 143 runs, both Opus at xhigh effort, both spec-writer. Sonnet: 0 of 133 runs (125 at high, 8 at medium). Opus at xhigh: 2 of 8 runs.
   - InvoiceGen 2026-12-15: 13 unanswered requests, 41.1 min lost, longest 6.6 min (the incident).
   - tenant-hub 2026-12-12 05:52: 2 unanswered, 3.0 min, 32.8 min total. A milder version of the same pattern, never flagged because nobody was watching.
   - The other 6 Opus runs (5 validators, 1 spec-writer) had no stall.
2. **Opus use is rare and mostly unjustified by results.** 8 runs: 3 spec-writers, 5 validators, all pinned `opus` per call. Average 21 min vs 5.2 min for Sonnet. No evidence in the transcripts of a tier or task reason.
3. **High tool-call counts are normal for Sonnet read-heavy agents.** Researcher p50 79 / p90 96 / max 106 calls in under 7 min. Spec-writer p50 50 / p90 104 / max 108 calls in about 10-16 min. Validator p90 68. A 15-read cap is far below what healthy runs use. Duplicate reads are rare (1 repeat in 467 spec-writer reads, 0 in researcher or validator), so high counts are breadth, not looping.
4. **Duration, not call count, is what separates the incident.** The longest healthy runs are test-verifiers (p90 22 min, max 29.5 min, 95-98 calls, mostly Bash running tests). Those are legitimate execution time, with 0 unanswered requests.
5. **Healthy spec-writer on Sonnet tops out at 16 min** (max 16.1, p90 15.8). So the planned 15 min budget would hard-stop about 10% of normal runs.
6. **Capped runs are far faster.** Sonnet at medium effort (8 runs, avg 2.5 min) vs Sonnet at high (125 runs, avg 5.2 min); includes the 1.2 min capped spec-writer. Confounded by task mix, so not a clean comparison.
7. **No main session or subagent in the week exceeded 110 calls.** Main sessions are long (up to 761 min) but made 79-150 calls over hours, mostly waiting on humans.

## Implications for the plan

- Replace the 15-read cap for spec-writer and the 80-read cap for researcher with limits derived from p90 plus margin (see table), or use a time and stall rule rather than a call count.
- Make the primary trigger the stall (unanswered request over 3 min) and Opus/xhigh without justification, not call count.
- Default effort to medium for read-only agents; require justification for xhigh. Effort looks tied to the Opus choice here (all xhigh runs were Opus), so confirm in spike S3 whether it is set by model or by the session.
- Keep `maxTurns` only as a generous backstop above p90.

| Agent | Healthy Sonnet p90 | Max seen | Proposed time budget | Proposed call backstop |
|---|---|---|---|---|
| researcher | 6.3 min, 96 calls | 6.9 min, 106 | 12 min | 150 |
| spec-writer | 15.8 min, 104 calls | 16.1 min, 108 | 25 min | 150 |
| validator | 6.6 min, 68 calls | 7.3 min, 79 | 15 min | 100 |
| test-verifier | 22.1 min, 81 calls | 29.5 min, 98 | 40 min | 130 |
| backend-builder | 4.4 min, 27 calls | 4.7 min, 33 | 15 min | 60 |
| frontend-builder | 3.4 min, 21 calls | 3.8 min, 25 | 15 min | 50 |
| story-writer | 6.8 min, 15 calls | 7.0 min, 26 | 12 min | 40 |

Caveats: small samples (11-22 runs per agent), one user, one week; "unanswered request" is inferred from the transcript structure and its cause (API retry, stalled stream, or unfinished response) is not established.
