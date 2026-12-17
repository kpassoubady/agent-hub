# Phase 0 spike results (Claude Code 2.1.332 and 2.1.346, scratch projects)

Method: `claude -p ... --setting-sources project --output-format stream-json --verbose` in a throwaway git repo with a probe subagent (`model: haiku`, `effort: low`, `maxTurns: 3`) and logging/rewriting hooks. Haiku/Sonnet only; no Opus. S1-S4 were run on 2.1.332 and re-run unchanged on 2.1.346 (the build that wrote the incident transcripts, installed side-by-side under /tmp, user install untouched): identical results.

| Spike | Result | Evidence |
|---|---|---|
| S1 hook identity | **Confirmed.** Inside a subagent, PreToolUse input carries `agent_id`, `agent_type`, `effort.level`, `transcript_path`, `session_id`, `tool_use_id`, `tool_input`. `model` was absent. The parent's own calls carry none of the agent fields | 10 Read hooks all had `agent_id=a57f...`, `agent_type=probe` |
| S2 `maxTurns` | **Counts model responses (turns), not tool calls.** 10 parallel reads in one response = 1 turn and was not cut off. A sequential agent with `maxTurns: 3` stopped after 3 reads and returned output marked PARTIAL, with the harness text "stopped at its 3-turn limit... Send the agent a message (SendMessage) to let it continue" | stream result |
| S3 frontmatter vs per-call | **Per-call wins for both model and effort.** Frontmatter `haiku/low`; call passed `sonnet/high`; the subagent ran `claude-sonnet-5-5` at effort `high`. With no per-call values, frontmatter applied (effort `low`, model haiku). The parent Agent call hook shows `tool_input.model` and `.effort` | hook log, stream models |
| S4 launch gate | **Feasible.** A `PreToolUse` hook with matcher `Agent` returning `updatedInput` (model and effort removed) made the same call run on `claude-haiku-5-5` at effort `low`, i.e. the frontmatter defaults. The hook sees the requested values before launch, so it can log, deny, or rewrite | gate.log, stream models |
| S5 nudge running agent | **Confirmed (2.1.346, `-p` stream-json input, background agent).** `SendMessage` to a running background agent returned success: "queued for delivery at its next tool round". The agent (8 planned sleeps) stopped after 4 and replied `FINAL: 4 sleeps done.` Limit: delivery waits for the agent's next tool round, so a request that is itself stalled cannot be nudged; only `TaskStop` helps there | agent transcript, stream |
| S6 stall repro | **Not attempted.** Needs a long Opus/xhigh run and may not reproduce on demand; the watchdog stall rule is independent of the cause | open |

## Consequences for the plan

- `maxTurns` is a count of API responses. Use fleet request counts (Sonnet p90: researcher 39, spec-writer 42, validator 29, test-verifier 70, backend 22, frontend 18, story-writer 8; max 78) plus margin, not call counts. Partial output is returned and resumable, so spec-writer does not need a `Write` carve-out just to survive a stop.
- Frontmatter `model`/`effort` are defaults only. The launch gate hook (S4) is the real enforcement; the written orchestrator rule is the fallback for other assistants.
- Hook-based per-agent read counting is possible (S1) but is a backstop; the stall watchdog and the launch gate matter more.

## Decisions applied (maintainer, 2026-12-15)

- spec-writer gets `Write`, hook-scoped to `<run state dir>/03-spec.md`; every other Write/Edit denied; no Bash.
- Standard spec-writer `maxTurns` about 30, resume via `SendMessage` when needed; the 15-minute watchdog is the primary control. Note for calibration: fleet spec-writer Sonnet runs had p50 15, p90 42, max 45 requests and up to 16 min, so a 30-turn / 15-min limit will interrupt roughly one in four healthy runs; the resume path and the skeleton-first rule are what make that cheap. Re-tune after real runs.

## Phase 2 verification (Claude Code 2.1.346, `tests/hooks/e2e-claude.sh`, 10 checks pass)

- Launch gate: a call with per-call `model: sonnet`, `effort: high` ran the subagent on Haiku (frontmatter); the same call with `[override: architecture]` in the description ran Sonnet. Both decisions are logged.
- Budget hook: a test `spec-writer` attempted five operations. The write to `.claude/feature-factory/<slug>/03-spec.md` succeeded; writes to `src/evil.txt` and to `02-story.md` in the same state dir, an Edit and a Bash command were all refused, and the stream shows the agent attempted each one.
- Finding: Claude Code treats `.claude/` as a protected path. In `default`, `acceptEdits`, `dontAsk` and `bypassPermissions`, a non-interactive subagent's Write there is refused ("sensitive file") even with a hook `allow` decision or a `Write(...)` allow rule. In `auto` mode (the mode in the incident transcripts) it succeeds. The docs say bypass mode skips these prompts; 2.1.346 `-p` behaved differently, so the docs and the build disagree. The agent text and the feature-factory Step 3 now cover the fallback (return the brief; the orchestrator saves it).
- Watchdog replay (`tests/hooks/test_agent_hooks.py`): on the sanitized 56-minute transcript the first stall is flagged once the first unanswered request is 180 s old (minute 3.7); no flag at minute 3, flagged at minutes 4, 5, 10 and 15 (exit 2). Full-run numbers match the verified transcript: 82 tool calls, 54 requests, 40 responses, 66,847 output tokens. Healthy researcher and capped spec-writer fixtures are quiet.

## Hook wiring and live verification (2026-12-15, user settings)

- `~/.claude/settings.json` backed up to `~/.claude/settings.json.bak-agent-guardrails-20261214-193214` (sha256 814d3a01...). Two `PreToolUse` entries appended (matchers `Agent` and `Write|Edit|MultiEdit|NotebookEdit|Bash`, commands `python3 "$HOME/.claude/hooks/<script>" || exit 0`); the rest of the file is unchanged (diff is additions only), JSON valid, mode 600 kept. The three scripts were copied to `~/.claude/hooks/`. Rollback: `cp ~/.claude/settings.json.bak-agent-guardrails-20261214-193214 ~/.claude/settings.json` (restored copy checksum-compared against the original; the live file was not rolled back).
- Live check through the user settings on 2.1.346, auto mode, scratch project: hub agent `validator` with per-call sonnet/high ran on Haiku (stripped, logged); non-hub agent `probe` with the same call ran on Sonnet (untouched); the `spec-writer` test double wrote only `03-spec.md`, and its write elsewhere, Edit and Bash were refused.
- Why Opus ran at `xhigh`: `~/.claude/settings.json` has `modelSettings` with `claude-opus-5-5: xhigh` (and Sonnet 5.5 medium, Haiku high). Effort came from the user's per-model default, not from the orchestrator. The agent frontmatter `effort` overrides it for hub agents, so spec-writer on Opus (if overridden) would still inherit `xhigh` unless the call or frontmatter says otherwise.
