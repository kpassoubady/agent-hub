# Agent Hub — Plan

**Purpose:** A single repo that holds reusable Claude Code agents, skills, hooks, and rules that work across *any* of my projects. Project-specific agents (e.g. bookbuilder's chapter validator) stay in their respective project repos.

**Source material:**
- [agent-hub-1.md](../../docs/agent-hub-1.md) — 13-agent "run your business" playbook
- [agent-hub-2.md](../../docs/agent-hub-2.md) — 7-agent "software factory" chain

This file is the master plan. Nothing is built yet — only the design.

---

## 1. Goals & Non-goals

### Goals
1. One canonical place to define agents that are useful across projects.
2. Easy to install / sync into any project's `.claude/` directory (or `~/.claude/`).
3. Each agent works without knowing the project's domain — it reads project-specific facts from `CLAUDE.md` and `.agenthub-config.yaml`.
4. Versioned so projects can pin and upgrade deliberately.
5. Maintained by drift: every time an agent surprises me in a real project, the fix flows back to the hub.

### Non-goals
- Not a marketplace. Personal hub, one user.
- Not a runtime / hosting platform. These are static files that Claude Code loads.
- Not a place for business agents that need a specific founder's voice or competitor list — those stay in the consuming project.
- Not a replacement for project `CLAUDE.md` — the hub agents *consume* `CLAUDE.md`, they don't define it.

---

## 2. Hub vs Project — the sorting rule

> **An agent belongs in the hub if and only if it could be dropped into a brand-new repo and still do useful work after reading that repo's `CLAUDE.md`.**

Concrete test cases:

| Agent | Hub or Project? | Why |
|-------|-----------------|-----|
| PR Reviewer | Hub | Reads diff, applies generic standards. Standards live in `CLAUDE.md`. |
| Test Generator | Hub | Pattern is universal. Test framework discovered from project. |
| Bookbuilder chapter validator | Project | Encodes Tamil glossary book's specific chapter schema. |
| Research Agent (competitor monitor) | Project | Needs *this* business's competitor list, ICP, voice. |
| Backend Builder | Hub | Builder pattern is universal. Stack-specifics from `CLAUDE.md`. |
| Daily Standup | Hub | GitHub + Linear + calendar — generic across projects. |
| Cold Outreach Personalizer | Project | Needs *this* business's CRM, ICP, voice. |

---

## 3. Initial inventory (what to put in the hub)

### Tier 1 — the software factory chain (from doc 2)
All 7 are strong hub candidates. They're the backbone.

1. **researcher** — read-only codebase mapper. Runs first.
2. **story-writer** — turns feature idea into user story + acceptance criteria.
3. **spec-writer** — turns approved story into technical brief.
4. **backend-builder** — implements backend half + unit tests, scoped to backend folders.
5. **frontend-builder** — implements UI half + UI tests, scoped to frontend folders.
6. **test-verifier** — writes acceptance tests against the user story.
7. **validator** — read-only gap analysis against story + brief.

Plus one orchestrator skill: **feature-factory** — wires the chain and handles the three human pause-points.

### Tier 2 — generic dev agents from doc 1
8. **pr-reviewer** — slash command + (optional) GitHub hook.
9. **test-generator** — pre-commit-friendly; writes tests for un-tested functions.
10. **doc-writer** — post-merge; updates README/docstrings/docs when touched code is documented.
11. **refactor-tracker** — weekly grep for TODOs, FIXMEs, dup logic, >500-line files.
12. **bug-hunter** — Sentry/Linear listener that drafts fix PRs. (Hub agent + project-supplied credentials.)

### Tier 3 — operational utility agents from doc 1
These straddle the line. Hub if I can keep them domain-agnostic.

13. **daily-standup** — reads yesterday's commits + tickets, drafts a 4-line summary.
14. **inbox-triage** — sorts email into 4 buckets, drafts replies for top 2. (Needs Gmail MCP creds in project.)
15. **content-repurposer** — splits long-form into platform-shaped variants. *Keep neutral; voice comes from project config.*

### Explicitly NOT in the hub
- Research Agent (competitor monitor) — too business-specific.
- Content Agent (drafts in founder's voice) — too business-specific.
- Operations Agent (EA / chief of staff) — too business-specific.
- Customer Feedback Synthesizer — needs specific feedback sources per project.
- Cold Outreach Personalizer — needs specific CRM + ICP.

These can live as *templates* in the hub (a skeleton + instructions for filling in voice/competitors), but the working agent file lives in the project repo.

---

## 4. Repository structure

```
agent-hub/
├── README.md                       # what this is + install instructions
├── CHANGELOG.md                    # versioned changes per agent
├── VERSION                         # hub-wide semver tag
├── agents/                         # one file per agent
│   ├── researcher.md
│   ├── story-writer.md
│   ├── spec-writer.md
│   ├── backend-builder.md
│   ├── frontend-builder.md
│   ├── test-verifier.md
│   ├── validator.md
│   ├── pr-reviewer.md
│   ├── test-generator.md
│   ├── doc-writer.md
│   ├── refactor-tracker.md
│   ├── bug-hunter.md
│   ├── daily-standup.md
│   ├── inbox-triage.md
│   └── content-repurposer.md
├── skills/                         # multi-step orchestrators
│   ├── feature-factory/
│   │   └── SKILL.md
│   └── build-with-tests/
│       └── SKILL.md
├── hooks/                          # reusable pre-commit / post-merge hooks
│   └── block-secrets.sh
├── rules/                          # snippets projects can import into CLAUDE.md
│   ├── never-co-author.md
│   ├── tenant-isolation.md
│   └── no-mock-db-in-integration-tests.md
├── templates/                      # skeletons for project-specific agents
│   ├── research-agent.template.md
│   └── content-agent.template.md
├── bin/
│   ├── agent-hub-install           # copy/symlink hub into a project
│   ├── agent-hub-sync              # pull updates, respect local overrides
│   └── agent-hub-diff              # show what a project has changed vs hub
├── tests/                          # smoke tests per agent
│   └── ...
├── docs/                           # source material + design notes
│   ├── agent-hub-1.md
│   └── agent-hub-2.md
└── llm-context/
    └── plan/
        └── 00-agent-hub-plan.md    # this file
```

---

## 5. Agent file format

Every hub agent file has the same shape:

```markdown
---
name: backend-builder
version: 1.0.0
hub-source: agent-hub
description: Implements the backend half of an approved technical brief.
tools: Read, Edit, Write, Bash
scope: backend
inputs:
  - approved spec
  - researcher findings
  - project CLAUDE.md
human-checkpoint: false
---

# Job
One sentence.

# What it does
- bullet
- bullet

# What it cannot do
- bullet (hard constraints — copy from doc 2)

# Inputs it expects
...

# Output contract
...

# Project-specific config
Reads `.agenthub-config.yaml` keys:
- `backend.folders` — restricts file scope
- `backend.test-command` — how to run tests

# Failure modes
What to do when X.
```

The `version:` and `hub-source:` lines let `agent-hub-diff` detect drift.

---

## 6. How a project consumes the hub

Two modes — picked automatically by OS, overridable per project:

**Mode A — symlink (default on macOS / Linux).** `agent-hub install` symlinks selected agents into `<project>/.claude/agents/`. Edits to either side stay in sync. Best for a single-user setup where the hub is the source of truth and dogfooding is the point.

**Mode B — copy (default on Windows, opt-in elsewhere).** `agent-hub install --copy` copies files instead. Use when symlinks aren't reliable (Windows without dev-mode), or when a project genuinely needs a frozen snapshot. `agent-hub sync` pulls hub updates and warns on conflicts with local edits.

Either mode writes a `.agenthub.lock` file at project root recording which agents are installed at which versions.

**Selecting which agents to install.** `agent-hub install` reads `<project>/.agenthub-config.yaml`:

```yaml
agents:
  - researcher
  - story-writer
  - spec-writer
  - backend-builder
  - frontend-builder
  - test-verifier
  - validator
  - pr-reviewer
skills:
  - feature-factory
backend:
  folders: ["src/server", "src/api"]
  test-command: "npm test --workspace=server"
frontend:
  folders: ["src/web", "src/components"]
  test-command: "npm test --workspace=web"
```

---

## 7. Customization without forking

Three layers, from least invasive to most:

1. **Project config (`.agenthub-config.yaml`)** — folder scopes, test commands, framework hints. Most projects only need this.
2. **Project CLAUDE.md** — stack, conventions, don't-do list. Hub agents are written to defer to this.
3. **Local override file** — `<project>/.claude/agents/<name>.local.md` shadows the hub agent. `agent-hub sync` won't touch `*.local.md`. Use only when the agent's *job* needs to be different (rare).

If a project needs to fork an agent more than twice, that's a signal the hub agent is wrong — fix the hub, not the override.

---

## 8. Versioning

- Hub itself is semver tagged in `VERSION`.
- Each agent has its own `version:` in frontmatter, also semver.
- **Breaking change** = changed inputs/outputs/scope/tools. Bumps major.
- **Behavior change** = new check, new failure mode. Bumps minor.
- **Wording cleanup** = patch.
- `CHANGELOG.md` records per-agent changes.
- `agent-hub sync --check` reports which projects are behind and on what.

---

## 9. Quality & testing

Two layers of testing — hub agents need real verification, not vibes.

### a. Snapshot smoke tests
Per agent, a `tests/<agent>.snapshot.md` that records:
- example input
- expected output shape
- known-good output for at least one realistic scenario

Run on every PR to the hub. If the output diverges, either the snapshot or the agent is wrong.

### b. Real-project canary
Before tagging a hub release, run the new version against one real project (likely bookbuilder or this repo) for one real feature. Document the result in `CHANGELOG.md`. If it regresses, don't tag.

---

## 10. Maintenance workflow

**The drift loop.** Every time a hub agent surprises me in a project, ask: *would a fix in the hub have prevented this?* If yes, apply it to the hub, bump the agent's version, run snapshot + canary, tag.

**Cadence.**
- Per surprise: fix immediately if small.
- Weekly: triage open issues, batch small improvements into a minor bump.
- Monthly: review which agents haven't been touched and whether they're still useful.

**What lives where.**
- Bug in a hub agent → fix in the hub.
- Project-specific tweak → project config or local override, not the hub.
- New cross-project pattern emerging in one project → promote to hub via PR.

---

## 11. Build roadmap

Phased to avoid yak-shaving the infrastructure before any agent exists.

**Phase 0 — Bootstrap (this week)**
- Create repo structure (sections 4).
- Write README, agent file template, `.agenthub-config.yaml` schema.
- No agents yet.

**Phase 1 — The factory chain (week 1–2)**
- Build the 7 factory agents (researcher → validator).
- Build the `feature-factory` orchestrator skill.
- Wire snapshot tests for each.
- Canary on this repo: run the chain to build a small feature end-to-end.

**Phase 2 — Install tooling (week 2)**
- `agent-hub-install` script (copy mode).
- `.agenthub.lock` writer.
- `agent-hub-diff`.

**Phase 3 — Generic dev agents (week 3)**
- pr-reviewer, test-generator, doc-writer, refactor-tracker.
- Bring on `agent-hub sync`.

**Phase 4 — Operational utilities (week 4)**
- bug-hunter, daily-standup, inbox-triage, content-repurposer.
- MCP creds live in per-project `.env` files. Each agent file documents which env vars it needs and what scopes the token requires. `.env` is gitignored — credentials never enter the hub or any project repo.

**Phase 5 — Templates for project-specific agents (week 5)**
- Skeletons for research-agent, content-agent, etc.
- A `agent-hub scaffold <template>` command that drops the skeleton into a project's `.claude/agents/`.

**Phase 6 — Polish (ongoing)**
- Document the drift loop with real examples.
- Build a small dashboard (or just a `Makefile`) that runs all snapshot tests + canary.
- **`agent-hub doctor`** — health-check command that, for a given project, reports: agents that drifted from the hub, missing/invalid `.agenthub-config.yaml`, missing env vars for installed hosted agents, `CLAUDE.md` sections an agent expected but didn't find, broken symlinks. Prints a one-screen summary with actionable fixes.

---

## 12. Decisions made

Resolved during planning:

- **MCP credentials for hosted agents** → per-project `.env` (gitignored). Each agent documents the env vars it needs.
- **Symlink vs copy** → symlink is the default on macOS/Linux (best for single-user dogfooding); copy is the default on Windows (symlinks aren't reliable without dev-mode). Either can be forced with `--link` / `--copy`.
- **`agent-hub doctor` command** → in. Lands in Phase 6 as a first-class health check (drift, missing config, missing env vars, broken symlinks, expected `CLAUDE.md` sections).

## 13. Still open

To resolve before Phase 1 starts:

1. **Skill vs agent for `feature-factory`** — Claude Code skills can orchestrate agents. Confirm a single skill can pause for human approval and resume cleanly across the three checkpoints.
2. **How to scope folders for backend-builder / frontend-builder** — config-only, or does the agent need a hard-coded restriction? Test in canary.

---

## 14. Success criteria

In 90 days, the hub is working if:

- The 7-agent factory chain is installed in at least 2 projects (this one + bookbuilder or similar) and used for at least 3 real features.
- I can `agent-hub sync` a hub update into a project in under 30 seconds with no manual edits.
- At least 3 hub changes in `CHANGELOG.md` were triggered by real-project surprises (proving the drift loop runs).
- Project-specific agents (e.g. bookbuilder chapter validator) live in their projects, *not* in the hub — i.e., the separation held.
