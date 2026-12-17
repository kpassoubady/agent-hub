# Agent Hub — CLAUDE.md

A personal hub of reusable Claude Code agents, skills, and rules. Current version: see `VERSION`.

## Repository layout

```
agents/          one .md file per agent — the factory chain and adaptive planner
skills/          multi-step orchestrators (feature-factory, adaptive-engine, test-bootstrap, loop-engine, graph-engine, run-feedback, hub-improve)
hooks/           block-secrets.sh (git hook) and the Claude Code agent guardrails: agent-launch-gate.py, agent-budget.py, agent-watch.py, agent-hooks-check.py + agent-hooks.sha256
templates/       skeletons: agent-template.md, loop-template.md, loop-config-schema.yaml, graph-template.md
diagrams/        mermaid diagrams for the chain, distribution, drift loop, loop framework, graph engine
docs/            config-gate-guide.md, loop-guide.md, graph-guide.md, agent-budget-guide.md, and other references
llm-context/     LLM-readable context bundles (not installed; informational only)
install.sh       macOS/Linux installer — copies modules to ~/.claude/
install.ps1      Windows PowerShell installer
claude_install.sh / .ps1       aliases for install.sh / install.ps1
gemini_install.sh / .ps1       Gemini / Antigravity plugin installer
devin_install.sh / .ps1        Devin workspace sync wrappers (delegate to sync-devin.*)
sync-devin.sh / .ps1           Devin workspace sync (symlinks by default)
sync-github-copilot.sh / .ps1  GitHub Copilot workspace or global sync
install_all.sh / .ps1          run every installer in one command
agent-hub-detect.sh  auto-generate .agenthub-config.yaml for any project
VERSION          semver tag for the hub
CHANGELOG.md     release notes
```

## Agents

Each agent is a single markdown file under `agents/` with YAML frontmatter.

Required frontmatter fields:

```yaml
---
name: <agent-name>           # kebab-case, matches filename
version: 0.1.0               # semver; bump on any behaviour change
hub-source: agent-hub
description: <one sentence>
tools: Read, Grep, Glob      # comma-separated Claude Code tool names
scope: read-only | backend | frontend | test | other
model: haiku | sonnet | opus
effort: low | medium | high   # optional; default only — a per-call value overrides it
maxTurns: 30                  # optional; model responses (not tool calls) before it stops with partial output
inputs:
  - <input 1>
human-checkpoint: true | false
---
```

Agent body sections (in order): `# Job`, `# What it does`, `# What it cannot do`, `# Inputs it expects`, `# Output contract`, `# Project-specific config`, `# Failure modes`.

`model`, `effort` and `maxTurns` are defaults, not locks: a per-call `model`/`effort` on the Agent call wins. `feature-factory`'s launch contract is what keeps them honored; see `docs/agent-budget-guide.md`.

Use `templates/agent-template.md` as the starting point for new agents.

## Skills

Each skill lives in `skills/<name>/SKILL.md` with frontmatter (`name`, `version`, `hub-source`, `description`). Skills orchestrate agents; they do not implement features directly.

The `adaptive-engine` skill is a thin wrapper around `feature-factory`'s fixed chain, not a replacement for it. A `planner` agent decides only whether a feature needs extra pre-gates (preconditions) or post-gates (independent verification) around the chain, which always runs as a single opaque `feature-factory-chain` node — the planner never re-derives the chain's own 7 agents. In the common case it declares zero extra gates and recommends `/feature-factory` directly. See `docs/adaptive-engine-guide.md`.

The `loop-engine` skill provides the generic loop protocol `DISCOVER → PLAN → EXECUTE → VERIFY → ITERATE`. New iterative skills should use it rather than re-implementing retry logic. See `docs/loop-guide.md` and `templates/loop-template.md`.

The `graph-engine` skill provides the generic multi-node protocol (nodes, edges, parallel fan-out/fan-in, reality anchors) for skills that need more than one loop — e.g. concurrent independent agents that reconcile before continuing. It composes `loop-engine` for each node's own retries, and maps onto Claude Code's native dynamic-workflow primitives (`agent()`, `parallel()`) when available. New skills with more than one node should use it rather than hand-writing fan-out prose. See `docs/graph-guide.md` and `templates/graph-template.md`.

The `test-bootstrap` skill installs a minimal real test framework and one passing smoke test per side for a project that has none — common in POC/MVP repos. It runs the `test-bootstrapper` agent, and is the answer when `agent-hub-detect.sh` flags `test.folders` as unconfirmed (`REPLACE_ME` in the generated config). It is scaffolding only: `test-verifier` still writes feature-specific acceptance tests inside `feature-factory`, and coverage-raising agents still do the work of raising coverage on existing code.

The `run-feedback` skill runs mechanical (grep/count/diff, never self-graded) checks against a just-completed `feature-factory`/`adaptive-engine` run and writes a scorecard plus zero or more hub-change proposals. It's invoked automatically at both skills' final checkpoint and files proposals to `llm-context/feedback/inbox/` when the hub is present locally. The `hub-improve` skill is its consumer: invoked standalone by the hub maintainer (not wired into any project's automatic run), it clusters inbox findings by target file, recomputes recurrence itself, and drafts a proposal only for a cluster with ≥2 independent runs (or one `high`-severity run with re-verified evidence) — then applies **only** what a human explicitly approves, one candidate at a time. Neither skill auto-applies a hub-file edit under any condition.

## Project-specific configuration consumed by the agents

Consuming projects place `.agenthub-config.yaml` at their root. Run `./agent-hub-detect.sh` from the hub against any project to auto-generate it.

**It is required.** `feature-factory` Step 0 and `adaptive-engine` Phase 0 are blocking gates: a missing config is generated and confirmed (accept/edit/abort), an invalid one stops the chain, and a valid one is written to `00-config-resolved.md` which every downstream agent reads instead of re-deriving. See `docs/config-gate-guide.md`. Schema v2:

```yaml
project:
  shape: full-stack | backend-only | frontend-only | library
  language: node
  framework: vite
backend:
  folders: [...]
  files: [...]          # optional — files owned by this side inside a shared folder
  test-command: "..."
  typecheck-command: "..."
  lint-command: "..."
frontend:
  folders: [...]
  files: [...]          # optional — e.g. Next.js src/app/page.tsx, layout.tsx
  ...
test:
  folders: [...]
  acceptance-framework: playwright
  command: "..."        # existing test command; full suite when tiers are enabled
  fast-command: "..."   # optional; pair with slow-command
  slow-command: "..."   # optional; pair with fast-command
build:
  parallel-builders: auto | always | never   # default auto
workflow:
  autonomy: supervised | guided | autonomous  # default supervised; see docs/autonomy-guide.md
  stop-on: [...]                              # autonomous only; risk triggers that still pause
  batch-limit: 3 | <positive int> | all       # default 3; features per --batch invocation; --limit overrides
ui-gate:                # optional; setting command opts the repo in (enforced), omitting it is warn-only
  command: "..."        # run from repo root with the run directory as its argument; exit 0 pass, 3 auth/environment
  trigger-paths: [...]  # diff paths that trigger the gate without a [UI] tag, e.g. [app/, components/]
  exclude-paths: [...]  # e.g. [app/api/]
  roles: {<role>: <authenticated route>}
  session-dir: .auth
  login-command: "..."  # human-run; saves <session-dir>/<role>.json
  seed-command: "..."   # resets and seeds the test database; refuses non-test hosts
  dev-server-command: "..."
```

`project.shape` controls which agents run. Missing or invalid config → Step 0 blocks (it no longer assumes `full-stack`). `backend.folders` and `frontend.folders` must not overlap — the gate rejects a config where one contains the other, since each is a hard scope restriction for its builder. `build.parallel-builders` controls whether `feature-factory`'s backend/frontend step (Step 4) runs sequentially or in parallel; `auto` defers to `spec-writer`'s per-feature `API contract confidence` line.

`test.fast-command` and `test.slow-command` are optional and must be configured together. With both set, configure `test.command` to select the complete suite for explicit full verification, CI, and release checks; Feature Factory always runs the fast suite and runs slow tests only when the feature's mapped coverage requires them. Without the pair, the existing `test.command` behavior is unchanged. See `docs/test-tiering-guide.md`.

`ui-gate` is optional. When `command` is set, `feature-factory` requires Playwright evidence for every `[UI]` acceptance criterion and a passing gate exit before `PR_READY`; without it the gate only warns. Its commands are exempt from the Step 0 "commands resolve" check, so a repo can opt in before its scripts exist (the gate then fails closed). See `skills/feature-factory/SKILL.md` Steps 5 and 6.

## What belongs here

Only generic agents that work in any repo after reading that repo's `CLAUDE.md`. Do NOT add:
- Project-specific agents (live in that project's repo)
- Personal or private agents (live in `~/.claude/agents/` or a private overlay)
- Credentials or secrets
- Feature-factory run state (`<project>/.claude/feature-factory/` — gitignored in consuming projects)

## Formatting conventions

- Markdown linting: governed by `.markdownlint.json` (permissive — most rules off; MD001 and MD047 enforced).
- Agent filenames: `kebab-case.md`.
- No trailing whitespace required; line length unrestricted (MD013 off).
- Mermaid diagrams go in `diagrams/` as standalone `.md` files.

## Versioning and releases

- Hub-wide semver in `VERSION`. Bump it and add an entry to `CHANGELOG.md` for every release.
- Individual agent files also carry `version:` in frontmatter — bump the agent version on any behaviour change, independently of the hub version.
- Commit message style: `feat:`, `fix:`, `chore:`, `docs:` prefixes; scope optional.

## Installation (for reference)

```bash
./install_all.sh          # install/sync into all supported assistants
./install.sh              # install all modules to ~/.claude/
./claude_install.sh -p /path  # per-project install to /path/.claude/
./gemini_install.sh       # install plugin to ~/.gemini/config/plugins/agent-hub/
./sync-devin.sh /path     # sync workflows to /path/.devin/workflows/
./sync-github-copilot.sh --global  # sync agents/skills to ~/.copilot/
```

After install, `/feature-factory <description>` or `/adaptive-engine <description>` in Claude Code or Devin launches the orchestrator.
