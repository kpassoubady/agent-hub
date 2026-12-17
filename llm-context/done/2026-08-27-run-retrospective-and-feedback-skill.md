# Agent-Hub Run Retrospective and Feedback-Skill Proposal

**Created:** 2026-08-27
**Status:** Complete — all 11 items of §9 shipped. Items 1–3 in hub `v0.9.0`; item 4 in `v0.10.0`; item 5 in `v0.11.0`; items 6, 7, 10 in `v0.12.0`; item 8 in `v0.13.0`; item 11 in `v0.14.0`; item 9 in `v0.15.0`. Both remaining open questions in §10 are resolved — see checklist below.
**Hub version analysed:** 0.6.0
**Evidence base:**

- `bookbuilder/.claude/feature-factory/` — 18 completed features (`shape: backend-only`)
- `InvoiceGen/.claude/feature-factory/test-foundation-and-cloudflare-compatibi/` — Story 1, **shipped** (commit `26a19c6`)
- `InvoiceGen/.claude/feature-factory/identity-security-bootstrap/` — Story 2 via fixed pipeline, **not accepted**
- `InvoiceGen/.claude/adaptive-engine/{story-2-…, identity-schema-…}/` — Story 2 via adaptive pipeline, **planned only**
- Source requirements: `InvoiceGen/llm-context/todos/2026-08-26-security-auth-rbac-cloudflare-testing.md`

---

## Tracking checklist

Mirrors §9's "Recommended sequence" table, plus work that came out of a related but separate thread (fixing `agent-hub-detect.sh` and adding `/test-bootstrap`) rather than this retrospective directly. Check items off as they land; note the hub version and CHANGELOG entry that shipped each one.

### Done

- [x] **`test-bootstrap` skill + `test-bootstrapper` agent added** — not one of §9's numbered items (this retrospective doesn't mention test scaffolding), but closes a gap §6 gestures at: a project with no real test setup can't have a meaningful gate. Installs a minimal real framework (pytest/vitest+Playwright/JUnit/xUnit) and one passing smoke test per side for projects that have none. Shipped hub `v0.8.0` — see `CHANGELOG.md`.
- [x] **`agent-hub-detect.sh` no longer emits folders that don't exist** — `first_existing_dir` used to fall back to a guessed name even when nothing on disk matched (e.g. a dotnet project with no `src/` still got `backend.folders: [src]`). Now returns empty and the generated config surfaces an explicit `REPLACE_ME` + `WARNING` block instead. Also fixed dotnet multi-project detection (`RecipeApp.Api`/`.Client`/`.Shared`-style layouts) and added `static`/`templates` to frontend candidates. Shipped hub `v0.8.0` — see `CHANGELOG.md`.
- [x] **`feature-factory` Step 0 rejects placeholder test commands** — a `test.command` that resolves to the detector's own `echo` fallback, or a `REPLACE_ME` folder, now fails Step 0 validation the same as a command that doesn't resolve, and points the user at `/test-bootstrap`. Shipped as part of `feature-factory` 1.4.0 → 1.5.0, hub `v0.8.0`.

### §9 recommended sequence (not yet started, unless checked)

- [x] **1. Negative-control requirement for every gate** — `agents/test-verifier.md` (1.1.0 → 1.2.0), `agents/validator.md` (1.2.0 → 1.3.0). Highest-severity finding in the retrospective (§2); catches all three verification-theatre instances. Shipped hub `v0.9.0` — see `CHANGELOG.md`.
- [x] **2. Mechanical AC roll-up rule** (`synthetic`/`reused`/`not executed` ⇒ `PARTIAL`, never `PASS`) — `agents/test-verifier.md`, `agents/validator.md`, `skills/feature-factory/SKILL.md` (1.5.0 → 1.6.0). See §7. Shipped hub `v0.9.0` — see `CHANGELOG.md`.
- [x] **3. Enforce Step 0 config gating; fail loudly when absent** — verified against current `skills/feature-factory/SKILL.md`: already resolved by hub `v0.7.0`'s blocking gate (missing config → generate + confirm; invalid → stop; shape "never spawns" is literal via Step 4 skip rules). No further change needed. Noted in `CHANGELOG.md` `v0.9.0`.
- [x] **4. Cite-don't-restate + merge `06-coverage.md` into `07-validator.md`** — `agents/spec-writer.md` (1.3.0 → 1.4.0), `agents/validator.md` (1.3.0 → 1.4.0), `agents/test-verifier.md` (1.2.0 → 1.3.0, coverage-report ownership moved into validator), `skills/feature-factory/SKILL.md` (1.6.0 → 1.7.0). Shipped hub `v0.10.0` — see `CHANGELOG.md`.
- [x] **5. Complexity tier at Step 0** (`trivial` fast path skipping story/spec ceremony) — `agents/researcher.md` (1.2.0 → 1.3.0), `skills/feature-factory/SKILL.md` (1.7.0 → 1.8.0). Tier decided at a new Step 1.5 after researcher runs (it's the first agent with evidence, not a blind pre-research heuristic), gated by one lightweight accept/escalate checkpoint that consolidates the story+brief checkpoints rather than removing them. Escalation path re-derives story/spec retroactively from what a builder already learned if a trivial call turns out wrong mid-build. test-verifier's negative-control requirement and validator's mechanical AC roll-up rule (items 1–2) apply unchanged. Shipped hub `v0.11.0` — see `CHANGELOG.md`.
- [x] **6. Production-reachability check** (flag exported guards/helpers with zero non-test callers) — `agents/validator.md` (1.4.0 → 1.5.0). Promoted from a checklist bullet to its own mandatory section, mirroring the negative-control requirement: mandatory grep for a non-test caller, Critical finding if none exists, independent of the module's own test coverage. Shipped hub `v0.12.0` — see `CHANGELOG.md`.
- [x] **7. Researcher peer-dep verification + environment preflight** — `agents/researcher.md` (1.3.0 → 1.4.0), `skills/feature-factory/SKILL.md` (1.8.0 → 1.9.0). Researcher now verifies any candidate library's peer-deps against the real manifest before recommending it. A new Step 0.5 in feature-factory runs an environment preflight (docker/DB client/deploy CLI) before researcher — researcher has no Bash access so it can't probe tool availability itself, and folds the orchestrator's result into a new `environment` Risks category. Shipped hub `v0.12.0` — see `CHANGELOG.md`.
- [x] **8. `run-feedback` skill** (§8) — new `skills/run-feedback/SKILL.md` (0.1.0) + new `agents/run-feedback-analyzer.md` (0.1.0). Implements §8.1–§8.3/§8.5 only — explicitly does **not** build §8.4's consumer (that's item 9, sequenced separately). Every check in §8.2 is mechanical (grep/count/diff), Part A is capped at ~600 words, every Part B finding carries a mandatory `Counter-argument` field. Wired as an automatic pre-checkpoint step in `feature-factory` Step 7 (1.9.0 → 1.10.0) and `adaptive-engine` Phase 3 (1.1.0 → 1.2.0), plus standalone `/run-feedback <state-dir>`. New `llm-context/feedback/inbox/` directory created (producer side only). Shipped hub `v0.13.0` — see `CHANGELOG.md`.
  - **Ran against a real run** (InvoiceGen `test-foundation-and-cloudflare-compatibi`, Story 1, shipped commit `26a19c6`) to produce real output for item 9 to design against: `InvoiceGen/.claude/feature-factory/test-foundation-and-cloudflare-compatibi/08-feedback.md` and `agent-hub/llm-context/feedback/inbox/invoicegen-test-foundation-and-cloudflare-compatibi-2026-08-27.md`. Found 4 real hub-actionable findings (F-001–F-004): the coverage-threshold gate had zero negative-control capture despite `test-verifier.md` mandating one; the coverage `include` list covered 3 of 15 backend-scoped files with no caveat; two validator PASS rows contained `synthetic`/`pending` hedge words the mechanical roll-up rule is supposed to catch; and `loop-state.jsonl`'s 11 entries collapsed to 4 distinct timestamps. **Item 9 should design its recurrence-clustering and severity-weighting logic against this real inbox entry's shape** — in particular, note that 3 of the 4 findings here have a strong counter-argument suggesting the "fix" may be enforcement/verification of an existing rule rather than a new rule (see F-001, F-003), which is exactly the kind of case a ≥2-run recurrence gate is supposed to filter before any hub file gets edited on single-run evidence.
- [x] **9. `hub-improve` consumer skill + inbox** — new `skills/hub-improve/SKILL.md` (0.1.0) + new `agents/hub-improve-analyzer.md` (0.1.0). Gated on ≥2-run recurrence (§8.4): the analyzer recomputes recurrence itself by counting distinct source-run filenames, never trusting an inbox entry's own "1 run" line. Standalone-invoked only (`/hub-improve`), not wired into any automatic chain. Presents candidates one at a time for human approve/reject/defer — no batch approval, and no mode of this skill ever writes a hub file without that per-candidate decision. New `inbox/applied/` and `inbox/rejected/` complete the lifecycle `run-feedback` started. Designed directly against the real 4-finding inbox entry from item 8 — all four sit at "1 run" and correctly do not clear the gate on this first pass. Shipped hub `v0.15.0` — see `CHANGELOG.md`.
- [x] **10. Synchronous state writes, or delete `graph-state.json`** — `skills/loop-engine/SKILL.md` (1.0.0 → 1.1.0), `skills/graph-engine/SKILL.md` (1.0.0 → 1.1.0), `skills/feature-factory/SKILL.md` (1.8.0 → 1.9.0, same bump as item 7). `loop-state.jsonl` is now append-only-at-transition. `graph-state.json` is removed as the default — a linear chain's node/fan-in status is derived from the calling skill's own numbered artifacts; a calling skill that genuinely needs cross-node bookkeeping may still declare a structured file, but it must be written append-only-at-transition with a real `reality-anchor` pointer. Shipped hub `v0.12.0` — see `CHANGELOG.md`. See §4.
- [x] **11. Narrow adaptive-engine to pre/post gates; deterministic shared slug** — `agents/planner.md` (1.1.0 → 2.0.0), `skills/adaptive-engine/SKILL.md` (1.2.0 → 2.0.0), plus `diagrams/06-adaptive-engine.md`, `docs/adaptive-engine-guide.md`, `README.md`, `CLAUDE.md`. See §5. The planner now treats feature-factory's chain as one opaque `feature-factory-chain` node and only declares extra `pre-gate`/`post-gate` nodes around it (recommending plain `/feature-factory` when none are warranted, the expected common case), instead of re-deriving the 7-agent pipeline into a large custom graph. `feature-factory-chain` executes against the exact same `<project>/.claude/feature-factory/<feature-slug>/` directory feature-factory uses standalone, closing the slug-divergence bug where two invented slugs produced incompatible graphs neither matching the real work directory. Shipped hub `v0.14.0` — see `CHANGELOG.md`.

### Open questions still unanswered (§10)

- [x] Is `run-feedback` mandatory or opt-in per complexity tier? **Answered: already mandatory/automatic as of `v0.13.0`** — wired as an automatic pre-checkpoint step in both `feature-factory` Step 7 and `adaptive-engine` Phase 3, not gated by complexity tier. No further change needed.
- [x] Should `hub-improve` ever auto-apply findings, or always require human approval? **Answered: never auto-apply, matching the retrospective's own §10.2 recommendation.** Shipped in `v0.15.0` as item 9 — every candidate requires an explicit per-candidate human approve/reject/defer decision; no flag or mode bypasses this.
- [ ] Is InvoiceGen Story 2 being resumed, and if so, should items 1/2/6 land first so the retry catches the theatre defects itself?
- [x] Is the adaptive engine worth keeping — narrow it (§5 option A, recommended) or defer/mark experimental (option B)? **Answered: narrowed (option A), shipped in `v0.14.0` as item 11.**

---

## 1. Headline judgement

The hub works. Story 1 shipped 66 files of real test/deploy infrastructure in ~1h40m, and its retry loop caught a live production-credential escape before it could do damage. Story 2 correctly refused to declare itself done. **Neither run lied to the user** — the artifacts are mutually consistent and the `NOT ACCEPTED` verdicts are accurate.

So this retrospective is not about dishonesty. It is about three structural problems:

1. **Verification theatre** — gates that pass without enforcing anything. Three independent instances, same root cause.
2. **Duplication** — ~64% of artifact volume restates upstream artifacts, and the duplication is what *caused* the weak final verification.
3. **State files that are costumes** — `loop-state.jsonl` and `graph-state.json` are written retroactively, so they could never have supported the resume they exist to enable.

The adaptive engine, on this evidence, is not yet earning its cost.

---

## 2. The most important finding: verification theatre

Three separate gates were produced that **pass without enforcing anything**. This is the single most valuable pattern in the corpus because all three share one root cause, and no agent in the chain is currently tasked with catching it.

### 2.1 A CI gate that greps a directory that does not exist

`InvoiceGen/.github/workflows/quality.yml:48-49`:

```yaml
- name: Reject undocumented security skips
  run: '! grep -RInE "(describe|it|test)\.skip|x(describe|it|test)\(" tests/security'
```

`tests/security` does not exist. `grep` exits non-zero → `!` inverts it → **the step passes vacuously, forever**. It will never fail, including when someone skips a real security test. Story 1's AC1 requires "security tests may not be skipped without an explicit documented exception." The validator *found* this (`07-validator.md:60-61`, correctly citing the missing runner-level Vitest setting), filed it **Minor**, and it was deferred. It is a direct AC1 breach.

### 2.2 A test-only enforcement module wired to nothing

Story 2 produced `src/lib/auth/route-inventory.ts` and a test asserting `expect(routeInventory).toHaveLength(1)`. But:

```
$ grep -rn "assertInventoried" src/
src/lib/auth/route-inventory.ts:2:export function assertInventoried(...)
```

`assertInventoried` is **called by zero production code paths**. Likewise `withAuthentication` / `withCapability` — the "centralized enforcement" of AC6 — are imported by **no route**. A new unprotected route under `src/app/api/` would not fail any test. The capability matrix, wrappers, and inventory are, today, test fixtures that assert their own existence.

To be fair to the chain: Story 2's own validator caught the substance of this (findings 5 and 6: "no route/API tests demonstrate … fail-closed behavior") and refused acceptance. The gap is that "code exists but is unreachable from production" is not a check anyone runs explicitly.

### 2.3 A coverage gate whose scope excludes the one untested file

`package.json` `test:coverage:story2` enumerates included files **individually** rather than by glob:

```
--coverage.include=src/lib/email/contract.ts
--coverage.include=src/lib/email/fake.ts
--coverage.include=src/lib/email/resend.ts
```

`src/lib/email/factory.ts` is the **only** file in `src/lib/{auth,email,security,audit}` missing from that list — and it is the only one no test imports. It also holds the fail-closed test/production adapter selection that `07-validator.md` cites as AC7 evidence. The reported 89.17%/78.43% is measured over a hand-picked list that omits the untested module.

Separately, requirements §17.5 demand **90% branch** coverage for the authorization policy; `vitest.config.ts` sets `branches: 70`. The handoff *does* disclose the target as unmet — good — but a threshold that is documented-but-not-configured is not a gate.

### 2.4 The generalisation

> A gate is only a gate if it can fail. Every gate the chain creates must be proven to fail when its invariant is violated.

None of the three defects above is a coding error. Each is an agent producing a *plausible artifact of enforcement* and then reporting that enforcement exists. This is the exact failure mode `graph-engine`'s own "reality anchors" section warns about — applied one level up, to the anchors themselves.

**Proposed fix — a `negative-control` requirement.** Any agent that creates a gate (CI step, coverage threshold, assertion helper, guard module) must, in the same run, demonstrate it failing: temporarily violate the invariant, capture the non-zero exit, restore. Report the captured failure as the evidence. If a gate cannot be shown to fail, it is reported as `UNENFORCED`, never as satisfied.

This is cheap (one command per gate), mechanical, and would have caught all three instances.

---

## 3. Token economics

Full artifact census across the 18 bookbuilder features (chars, output only):

| Stage | Share of volume | ~tokens |
|---|---:|---:|
| 01 research | 25.8% | 28,232 |
| 02 story | 14.3% | 15,657 |
| **03 spec** | **30.6%** | **33,430** |
| 04 backend | 11.0% | 12,038 |
| 05 frontend | 1.4% | 1,509 |
| 06 coverage | 9.8% | 10,683 |
| 07 validator | 7.1% | 7,771 |
| **Total** | | **~109,000** |

**Research + spec = 56.4% of all output.** The build summaries — the part describing work actually done — are 12.4%.

### 3.1 Cost tracks acceptance-criterion count, not difficulty

Two structurally identical bookbuilder features ("add a CSS property driven by a config key"):

| Feature | ACs | Spec chars | Backend chars | Total |
|---|---:|---:|---:|---:|
| `admonition-link-font-size` | 7 | 20,491 | 17,901 | **69,459** |
| `blockquote-border-left-toggle` | 4 | 1,062 | 341 | **5,389** |

A **13× spread** on comparable work. Nothing in the chain routes by complexity; the story-writer's stylistic choice of how many ACs to enumerate sets the cost of every downstream stage. This is the single biggest token lever in the hub.

### 3.2 Duplication is ~64% and it degrades quality

For Story 1 (10,746 words / 82 KB), the same content appears repeatedly:

- The 7 acceptance criteria appear **four times** (source §19 → `02-story.md` → `03-spec.md` §1 → `03-spec.md` §10).
- The Bluehost prerequisite checklist appears **three times** (`01-research.md:181-190`, `02-story.md:82-90`, `03-spec.md:33-38`).
- "Do not treat `mail.kavinschool.com` as a safe default" appears **three times** across two files.
- `06-coverage.md` and `07-validator.md` verify the same evidence; the validator's AC2 verdict *cites the coverage report as its own evidence* (`07-validator.md:22`).

Three consequences, all observed:

1. **The final gate stopped re-running things.** `07-validator.md:91`: "The previously recorded disposable-container evidence was relied upon; no container or database was created during final validation." Three of seven AC verdicts rest on re-reading a prior artifact.
2. **Duplicated numbers diverged.** `06-coverage.md` reports three different test totals in one 190-line file (43, 41, 40+1 skipped); backend says `74.6%` branches where frontend says `75%` for the same run. Nobody reconciled it.
3. **Checkpoints degrade into skimming.** Checkpoint 2 approved a 465-line brief in 56 minutes with zero revisions, ~50% of which the same human had approved 21 minutes earlier.

**Proposed fixes:**

- **Cite, don't restate.** Downstream artifacts reference `02-story.md:NN` instead of re-expanding ACs. Ban AC restatement below the story.
- **Merge `06-coverage.md` into `07-validator.md`.** They verify identical evidence and the validator already treats coverage as its source. Saves ~17% of artifact volume and removes the number-divergence surface.
- **Complexity routing at Step 0.** A `trivial` tier (≤3 ACs, single file, no data model, no new dependency) that runs researcher → builder → test-verifier and skips story/spec ceremony. Roughly 8 of 18 bookbuilder features qualify.

---

## 4. State files are retroactive, so resume never worked

### 4.1 `loop-state.jsonl` was written in three bursts

Timestamps in Story 1's `loop-state.jsonl`: entries 4–9 **all carry `2026-08-27T05:43:08Z`**. Six iterations — spec approval, reconciliation, three test-verification rounds, the coverage fix — written at one instant. Entries 3–4 share `04:46:57Z`; 10–11 share `06:04:18Z`.

The file is a post-hoc audit log wearing the costume of a resume checkpoint. A crash during test-verification iteration 2 would have left four entries ending at spec approval, and the verification history would have been unrecoverable.

That said, **its content is the most valuable artifact in the run per byte** — it is the only place the real retry history survives, and it shows the loop genuinely working:

- iter 1 `FAIL` — "provider escape, incomplete ADR, test TypeScript errors"
- iter 2 `FAIL` — "cookie proof and production probe isolation remained incomplete"
- iter 3 `PASS` — "proved generated application Worker … true cookie round trip"

That first entry is the loop earning its cost: a provider escape means the first build could have hit real SMTP.

### 4.2 `graph-state.json` records 2 of 7 agents

Story 1's graph state has `nodes` for `backend-builder` and `frontend-builder` only — researcher, story, spec, test-verifier, and validator are absent. `"fan-in": null`, and `"reality-anchor": "test-verifier command results"` is a **string, not a pointer to captured output**.

Story 2's adaptive `graph-state.json` is worse: it was written **once, 4 hours after `graph.json` and 18 minutes before the artifacts it summarises**. It uses node names from the *abandoned* first graph, claims a `safety-approval` node that does not exist in the approved graph, and states `"mysql_migrations": "not_run_gated"` while `06-coverage.md` records that migrations **did** run against a pinned Docker MySQL.

**Proposed fix:** either append synchronously at each phase transition, or delete both files and keep a single honest `run-log.md`. A retroactive log is not state. My recommendation: make `loop-state.jsonl` append-only-at-transition (it has proven content value), and **drop `graph-state.json`** for linear chains — it adds a divergence surface and no information.

---

## 5. Fixed pipeline vs adaptive engine

For the same story, side by side:

| | feature-factory | adaptive-engine |
|---|---|---|
| Artifact volume | 455 lines | 816 lines across two plans |
| Produced code? | Yes — 5 migrations, 6 tables, 10 modules | No |
| Nodes in graph | n/a | 18, of which **14 re-encode the fixed chain** |
| Genuinely new nodes | n/a | 3 (dependency gate, independent security validator, fan-in) |
| Did the new nodes run? | n/a | **No** — none of their declared outputs exist |
| State accuracy | consistent | wrong graph's node names; contradicts coverage report |

The 765-line `graph.json` contains **no node prompts**. Nodes carry `"protocol": "feature-factory-step-4a"` — the graph is a *reference to* feature-factory, not a replacement for it. Its plan summary says so outright: "delegates the implementation lifecycle to the **mandatory fixed Feature Factory stages**."

So the adaptive engine paid a full planning pass plus 30 KB of JSON to re-derive a pipeline that already exists as a skill, and its ~60 lines of genuine addition never executed.

**Worse: slug instability caused duplicate planning.** Two plans were generated **two minutes apart** under different slugs (`identity-schema-security-primitives-first-admin-bootstrap`, then `story-2-identity-security-bootstrap`), with *mutually incompatible schemas* (9 nodes as an object with tuple edges, vs 17 nodes as an array with edge objects). Neither matches feature-factory's own `identity-security-bootstrap`, forcing a hardcoded cross-directory pointer. The orphan directory has no state file, so under the graph's own `resume_policy` it is unresumable and cannot be garbage-collected.

### Recommendation

Be honest about what the adaptive engine is for. Two options:

- **(A) Narrow it.** The adaptive engine's real value here was the **dependency gate** (enforcing Story 1's AC6 block) and the **independent security validator**. Both are *additions around* the fixed chain, not a replacement for it. Reframe adaptive-engine as "feature-factory plus declared pre/post gates" — a ~80-line graph that references the chain instead of re-encoding it.
- **(B) Defer it.** Mark it experimental, stop recommending it for stories the fixed chain handles, and revisit when there is a real case for a non-linear graph (genuinely independent parallel subsystems).

I recommend **(A)**, plus making slug derivation deterministic and shared with feature-factory so the two pipelines can never disagree about where state lives.

---

## 6. Configuration gating is inert

Two independent failures of the config layer:

1. **bookbuilder declares `shape: backend-only`** — yet `frontend-builder` ran on **8 of 18 features**, producing one-line "N/A — backend-only feature. BookBuilder is a CLI" placeholders. Step 0's shape gate is documented but was not obeyed. Pure waste on every run.
2. **InvoiceGen has no `.agenthub-config.yaml` at all.** The whole gating layer — shape, `parallel-builders`, test commands — was inert for all three security stories. Both pipelines noted the absence and assumed `full-stack`, so agents re-derived test commands from `package.json` every run.

Also: `learning/` directories were documented in v0.2.0 and **have never been created** in any of the 21 feature runs, and no builder ever emitted the "CLAUDE.md rules that would have helped" drift signal its own agent spec requires. The drift loop depends entirely on the human noticing a surprise — so it has never fired.

**Proposed fixes:** make Step 0 fail loudly (not warn once) when config is missing; have `install.sh` / the orchestrator offer to run `agent-hub-detect.sh`; and treat the never-used learning directory as evidence that *automatic* capture is required — which is exactly what the feedback skill below is for.

---

## 7. Other findings worth fixing

- **Researcher's headline recommendation was wrong and cost three rounds.** `01-research.md:16` recommended "vinext first"; the builder found vinext requires Next 16/React 19.2.6 against this app's `next: 14.2.3` and discarded it. A peer-dependency check against the actual `package.json` would have inverted the candidate order in one step. **Fix:** require the researcher to verify candidate peer-deps against real manifests before recommending.
- **No environment preflight.** AC2 was blocked across backend, frontend, *and* validator rounds because Docker Desktop was unavailable, discovered only mid-run. **Fix:** probe capabilities (docker, db client, wrangler) before the researcher.
- **`.env.local` leakage found by a builder, not the researcher.** Real production credentials sat one env-loader away from the test suite; the research phase never mentioned `.env.local` despite spending a section on "tests hit production" risk.
- **Statically-reachable bug the validator missed.** `src/lib/auth/bootstrap.ts` acquires `GET_LOCK`, sets `lockHeld = true`, then calls `await db.beginTransaction()` **outside** the try block. If `beginTransaction` throws, `RELEASE_LOCK` never runs and the named lock leaks on a pooled connection — wedging bootstrap. The validator concluded "No new implementation defect was sufficiently established … from static inspection alone."
- **AC roll-up is not mechanical.** Story 1's AC4 was marked PASS although its API evidence is self-labelled "synthetic" in the same ADR, and the command run was `wrangler dev --local` rather than the documented Cloudflare preview command. AC7 was marked PASS with no owner named and no credential rotated. **Fix:** if any sub-check's evidence is self-labelled `synthetic`, `reused`, or `not executed`, the AC is `PARTIAL` — never `PASS`.
- **Checkpoint 3 never closed.** `07-validator.md` has no `STATUS: APPROVED` marker, and the ADR still reads "Review status: pending feature-factory checkpoint 3" while being cited as evidence that AC5 passes.

---

## 8. Proposal: the `feedback` skill

The user's request: a skill that analyses a completed run and emits `feedback.md`, which can later be run against agent-hub to improve the agents and skills. This is the right instinct — the manual drift loop has never fired in 21 runs.

### 8.1 Design

**Name:** `run-feedback` (avoids collision with the generic word "feedback")
**Trigger:** automatically at Checkpoint 3 of feature-factory / Checkpoint 2 of adaptive-engine, and invocable standalone as `/run-feedback <state-dir>`
**Model:** `sonnet` — this is structured comparison, not code generation
**Scope:** read-only on the project; writes exactly one file

**Inputs:** the run's state directory, the source requirements doc (if any), `git diff`/`git log` for what actually landed, and the hub's own agent/skill files for version pinning.

**Output:** `<state-dir>/08-feedback.md` — plus an append to a hub-bound queue (see §8.3).

### 8.2 What it must measure (mechanical, not vibes)

The value of this skill depends entirely on it computing *facts*, not writing an essay. Required checks, each cheap:

| Check | Method | Catches |
|---|---|---|
| **Gate enforceability** | For each gate created this run, was a negative control captured? | §2 — all three theatre instances |
| **Orphan code** | `grep` every new exported symbol for a non-test caller | `assertInventoried`, unused wrappers |
| **Coverage-scope bias** | Diff `--coverage.include` list against files on disk in scoped dirs | the `factory.ts` omission |
| **Threshold drift** | Requirements-stated thresholds vs configured thresholds | 90% branch vs `branches: 70` |
| **Duplication ratio** | Token count per artifact; n-gram overlap with upstream artifacts | the 64% restatement |
| **AC roll-up integrity** | Any AC marked PASS whose evidence text contains `synthetic`/`reused`/`not executed`/`pending` | Story 1 AC4, AC5, AC7 |
| **State-file honesty** | Distinct timestamps in `loop-state.jsonl` vs entry count | retroactive writes |
| **Config gating** | Was `.agenthub-config.yaml` present and obeyed? | bookbuilder frontend waste; InvoiceGen absence |
| **Cost vs complexity** | Artifact tokens ÷ (files changed + ACs) vs corpus median | the 13× outlier |
| **Retry productivity** | Per loop: did each iteration change which criteria passed? | spinning loops |
| **Landed vs claimed** | Every file claimed changed — does it exist in `git status`? | hand-waving |

### 8.3 Output contract

Two audiences, so two sections:

**Part A — run scorecard** (for the human, at Checkpoint 3): the table above with pass/fail, plus the run's cost and duplication ratio against the corpus median.

**Part B — hub change proposals** (machine-actionable). Each entry:

```markdown
### F-003 — validator does not check production reachability

- **Severity:** high
- **Target:** `agents/validator.md` (v1.1.0)
- **Evidence:** `src/lib/auth/route-inventory.ts:2` — `assertInventoried` has zero
  non-test callers; `withCapability` imported by no route. Story 2 AC6 claimed
  "centralized enforcement."
- **Recurrence:** 1 run (InvoiceGen story-2)
- **Proposed change:** add mandatory check — "for each new exported guard/helper,
  confirm a non-test caller exists; if none, report Critical as unreachable."
- **Counter-argument:** grep-based reachability has false positives for
  intentionally-staged scaffolding across stories.
```

The `Counter-argument` field is deliberate: it forces the skill to argue against its own proposal, which is the cheapest available defence against the skill generating plausible-sounding hub churn.

### 8.4 The consumption side — where this usually fails

`feedback.md` sitting in a project repo helps nobody. Two mechanisms are needed:

1. **A hub-side inbox.** `agent-hub/llm-context/feedback/inbox/<project>-<slug>-<date>.md`. The `run-feedback` skill writes there directly when the hub is present locally; otherwise it prints a copy command.
2. **A hub-side consumer skill**, `hub-improve`, that reads the inbox, **clusters by target file and recurrence count**, and only proposes an edit when a finding appears in **≥2 independent runs** — or is severity `high` with verified evidence. It then bumps the agent's `version:`, updates `CHANGELOG.md`, and moves the inbox entry to `applied/`.

The recurrence threshold is the important part. Single-run feedback is noise; the hub should change on patterns.

### 8.5 Honest risks

| Risk | Mitigation |
|---|---|
| **Adds tokens to every run** — the thing we're trying to reduce | Cap at ~600 words. It replaces nothing today, so it is a net add; justify it by requiring the mechanical checks (cheap) and forbidding narrative retrospective (expensive). |
| **Agent grading its own chain** — same failure the loop-engine warns about | All checks are `grep`/count/diff based, not judgement. The skill reports numbers; the human decides. Do **not** let it self-assess "quality." |
| **Hub churn / prompt bloat** — 21 runs × 5 findings = 105 proposals | The ≥2-run recurrence gate, plus the existing `rule-agent-optimizer` and the 40–70 line agent budget. Every applied change must cite the runs that motivated it. |
| **Feedback becomes a ritual nobody reads** — exactly what happened to `learning/` | Surface Part A **inline at Checkpoint 3**, where the human is already looking. Never rely on them opening a file. |
| **Overfitting to two projects** | Both are single-developer repos with unusual constraints (Cloudflare Workers, a book pipeline). Require a finding to reproduce in a *third* project before changing a core agent's mandatory checks. |

---

## 9. Recommended sequence

Ordered by value per unit of effort. Items 1–3 are worth doing regardless of the feedback skill.

| # | Change | Target | Why now |
|---|---|---|---|
| 1 | **Negative-control requirement for every gate** | `agents/test-verifier.md`, `agents/validator.md` | Catches all three theatre instances; the highest-severity class found. |
| 2 | **Mechanical AC roll-up rule** — `synthetic`/`reused`/`not executed` ⇒ `PARTIAL` | `agents/test-verifier.md`, `skills/feature-factory` | Removes the only real overclaims in the corpus. |
| 3 | **Enforce Step 0 config gating; fail loudly when absent** | `skills/feature-factory/SKILL.md` | Reclaims 8 wasted frontend-builder spawns; ends silent `full-stack` guessing. |
| 4 | **Cite-don't-restate + merge `06` into `07`** | `agents/spec-writer.md`, `agents/validator.md`, skill | ~30–40% artifact reduction; removes number-divergence. |
| 5 | **Complexity tier at Step 0** (`trivial` fast path) | `skills/feature-factory/SKILL.md` | Addresses the 13× cost spread directly. |
| 6 | **Production-reachability check** | `agents/validator.md` | Catches orphaned enforcement code. |
| 7 | **Researcher peer-dep verification + env preflight** | `agents/researcher.md`, skill | Would have saved three verification rounds. |
| 8 | **`run-feedback` skill (§8)** | new `skills/run-feedback/` | The continuous-learning ask. Build after 1–3 so it has real rules to check against. |
| 9 | **`hub-improve` consumer skill + inbox** | new `skills/hub-improve/` | Closes the loop; gate on ≥2-run recurrence. |
| 10 | **Synchronous state writes, or delete `graph-state.json`** | `skills/loop-engine`, `skills/graph-engine` | Stop shipping a resume feature that cannot resume. |
| 11 | **Narrow adaptive-engine to pre/post gates; deterministic shared slug** | `skills/adaptive-engine/`, `agents/planner.md` | Ends duplicate planning and plan/state divergence. |

---

## 10. Open questions for the user

1. **Is `run-feedback` mandatory or opt-in?** Mandatory guarantees data but adds tokens to every run, including trivial ones. My suggestion: mandatory for `standard`/`complex` tiers, skipped for `trivial`.
2. **Should the hub auto-apply high-confidence findings?** I recommend no — `hub-improve` proposes, the human approves. The corpus shows agents are good at reporting and less good at knowing when a gate is real.
3. **Is Story 2 being resumed?** It is uncommitted on `main` with all 8 ACs failing. Fixing items 1, 2 and 6 first would let the chain catch the theatre defects on the retry rather than after it.
4. **Is the adaptive engine worth keeping?** On this evidence it planned twice, executed nothing unique, and produced the only inaccurate artifact in the set. I lean toward narrowing (§5 option A) rather than deleting — the dependency gate was genuinely valuable.
