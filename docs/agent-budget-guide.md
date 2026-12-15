# Agent Budgets, Model Routing and Stop/Resume

Why this exists: a `spec-writer` launched on Opus at `xhigh` effort ran 56 minutes and was stopped by the user with no output. 41 of those minutes were API requests with no recorded response. The same task later finished in about a minute on Sonnet at `medium` effort. A seven-day scan of 143 subagent runs found response stalls only on Opus/`xhigh` (2 of 8 runs; 0 of 133 on Sonnet).

## What is enforced where

| Control | Where | Strength |
|---|---|---|
| Default `model`, `effort`, `maxTurns`, `tools` | agent frontmatter | Default only. A per-call `model` or `effort` on the Agent call overrides it. |
| `maxTurns` | agent frontmatter | Native. Counts model responses, not tool calls (ten parallel reads are one turn). At the limit the agent returns partial output marked PARTIAL, and it can be resumed with `SendMessage`. |
| Launch contract (no per-call model/effort without a justification) | `feature-factory` skill | A written rule the orchestrator follows. |
| Launch gate hook | `hooks/agent-launch-gate.py` | `PreToolUse` hook on `Agent`: strips a per-call `model`/`effort` unless the description carries `[override: architecture\|security\|recovery-after-failure]`. Fails open. |
| Draft-path confinement | `hooks/agent-budget.py` | `PreToolUse` hook: `spec-writer` may `Write` only `<project>/.claude/feature-factory/<slug>/03-spec.md`; its Edit, MultiEdit, NotebookEdit and Bash are denied. Other agents and the main session are untouched. |
| Stall and budget watchdog | `hooks/agent-watch.py` | Reads the transcript; flags an API request with no response for 3 minutes (stall) and elapsed time against the budget. Exit 2 on stall or over budget. |

The hooks are Claude Code specific; other assistants (Devin, Copilot, Gemini) get the written rules only. Verified on Claude Code 2.1.346 (`tests/hooks/e2e-claude.sh`).

## Installing the hooks

The installers copy `hooks/` to `~/.claude/hooks/`. Add this to the project's `.claude/settings.json` (or `~/.claude/settings.json`), adjusting the path:

```json
{"hooks": {"PreToolUse": [
  {"matcher": "Agent", "hooks": [{"type": "command", "command": "python3 \"$HOME/.claude/hooks/agent-launch-gate.py\" || exit 0"}]},
  {"matcher": "Write|Edit|MultiEdit|NotebookEdit|Bash", "hooks": [{"type": "command", "command": "python3 \"$HOME/.claude/hooks/agent-budget.py\" || exit 0"}]}
]}}
```

The `|| exit 0` matters: a missing script makes Python exit with code 2, which Claude Code treats as a blocking hook error. The hooks themselves signal a denial through their JSON output, never through the exit code.

The launch gate only touches the hub's own agent types (researcher, story-writer, spec-writer, backend-builder, frontend-builder, test-verifier, validator, planner), so a user-level install leaves Explore, general-purpose and your own agents alone. Set `AGENT_GATE_TYPES` (comma-separated, or `*`) to change that. The budget hook only restricts the agent type `spec-writer`, wherever it is defined.

Permission-mode caveat: Claude Code treats `.claude/` as a protected path. A background `spec-writer` can write its draft there only in `auto` mode (verified; the budget hook allows the path explicitly). In `default`, `acceptEdits`, `dontAsk` and `bypassPermissions` the Write is refused as a "sensitive file" even with a hook allow or an allow rule. The feature-factory preflight warns when the session is not in `auto` mode. In that case the agent returns the brief as its final message and the orchestrator saves `03-spec.md`; you lose only the survive-an-interrupt property. The state directory stays in `.claude/` by design.

Fail-open needs detection. The hooks never block a tool call because of their own failure, so a deleted, corrupted or stale script, a missing `python3`, or a removed settings entry would silently turn enforcement off. `hooks/agent-hooks-check.py` reports exactly that (exit 1, "ENFORCEMENT IS NOT FULLY ACTIVE"): missing or modified scripts (against `agent-hooks.sha256`), copies that differ from the hub (`--hub <hub>/hooks`), hooks not wired in user, project or project-local settings, a failed smoke test, and fail-open errors logged to `~/.claude/agent-hooks-errors.log` in the last 24 hours. `feature-factory` Step 0.5 runs it. After changing a hook script, refresh the manifest with `python3 hooks/agent-hooks-check.py --write-manifest`; a unit test fails if you forget. Copy all of `hooks/` when updating an install, since the manifest travels with the scripts.

Watchdog usage: `python3 ~/.claude/hooks/agent-watch.py` (newest unfinished run), `--agent <id>`, `--watch`, `--json`, `--asof-minute N` to replay a past run. Tests: `python3 -m unittest discover -s tests/hooks`; the end-to-end script needs a Claude Code CLI and makes a few Haiku/Sonnet calls.

## Model and effort routing

1. Use the agent's frontmatter defaults. Pass no `model` and no `effort` on the Agent call.
2. Override only for `architecture`, `security` or `recovery-after-failure`, and write the reason in `00-agent-launches.md`. A first attempt is never `recovery-after-failure`.
3. An override to Opus, or effort above `medium`, gets the 15-minute budget below and a narrow, timeboxed question, not the whole deliverable. Let Sonnet draft; ask Opus to review one decision.

## Budgets

Starting values from a seven-day fleet scan (Sonnet; p90 of healthy runs) with margin. They are defaults to recalibrate from real runs, not measured limits.

| Agent | Healthy p90 | Time budget | `maxTurns` | First artifact |
|---|---|---|---|---|
| researcher | 6.3 min, 39 responses | 12 min | 80 | report at end acceptable |
| story-writer | 6.8 min, 8 responses | 12 min | 20 | draft at end acceptable |
| spec-writer | 15.8 min, 42 responses | 15 min | 30 | complete draft in `03-spec.md` by minute 5 |
| validator | 6.6 min, 29 responses | 15 min | 60 | findings by minute 8 |
| test-verifier | 22.1 min, 70 responses | 40 min | 140 | first test by minute 15 |
| backend-builder | 4.4 min, 22 responses | 15 min | 45 | first diff by minute 8 |
| frontend-builder | 3.4 min, 18 responses | 15 min | 40 | first diff by minute 8 |

The spec-writer limits are deliberately below its healthy p90. Its 10-read cap applies only before the first draft; after that it may read to refine within the 30-turn and 15-minute limits, because healthy runs read 50 to 100 files. Expect roughly one healthy run in four to be turn-limited or hit the 15-minute mark; the resume path below makes that cheap. Recalibrate after real runs.

## Monitoring while an agent runs

Run any agent that may exceed a few minutes in the background and check it every 1 to 2 minutes. What to check: time of the last response, number of responses so far, whether the output file exists.

| Trigger | Action |
|---|---|
| An API request with no response for 3 minutes | Stall. Tell the user the agent, model, effort and elapsed time. `TaskStop` it. Relaunch on the default model with the saved draft. A nudge cannot reach a request that is itself stalled. |
| 50% and 80% of the time budget | Heartbeat line, then a warning to the user. |
| Budget reached, or `maxTurns` reached | `TaskStop` if still running, salvage the output file, then resume or relaunch narrower. |
| 2x budget, or no artifact | Add a short postmortem note to `00-agent-launches.md`. |

## Stop and resume

- `SendMessage` to a running background agent is queued and delivered at its next tool round. Use it to say "finish the draft now and list gaps as open questions".
- `SendMessage` to a stopped, finished or turn-limited agent resumes it with its context. Prefer this to restarting.
- A draft file written by the agent (`STATUS: DRAFT`) survives a manual interrupt or crash; a returned message does not. This is why `spec-writer` has `Write`, limited to its one draft path.
- Resume at most twice per invocation; then stop and ask the user whether to relaunch narrower, change model, or abandon.

## Calibration

Review `00-agent-launches.md` and `run-events.jsonl` after a few runs. Move a budget only on evidence: raise it if healthy runs are being interrupted, lower it if stalls or slow runs are being found too late. Keep any call or turn cap above the healthy p90.
