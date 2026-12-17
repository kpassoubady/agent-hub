# PR #12 Review Fixes — Run Event Contract

**Created:** 2026-12-12
**Status:** Fixed and pushed — 10 of 10 items fixed in `413a646`; second-review follow-up (paired `verification_started`/`verification_completed` events, Step 5 `report_ref`) in `e74ebf7`. PR description updated. Merged 2026-12-12 as squash commit `66e9150` on `main`; branch deleted.
**PR:** [#12 Define versioned run events and auditable verification outcomes](https://github.com/kpassoubady/agent-hub/pull/12)
**Branch:** `scratch/devin/feature-factory-event-contract` (reviewed at commit `7ba47e1`)
**Target release:** v0.18.0 (unreleased, introduced by this PR)

---

## How to pick this up

1. `git checkout scratch/devin/feature-factory-event-contract && git pull`
2. Fix the items below on the PR branch. Items 1–3 should land before merge; items 4–10 are recommended.
3. Version handling: v0.18.0 is not released yet, so keep the versions this PR already set (`feature-factory` 1.13.0, `loop-engine` 1.2.0, `graph-engine` 1.2.0, `run-feedback` 0.2.0, `run-feedback-analyzer` 0.2.0, `test-verifier` 1.4.0, `validator` 1.6.0, `spec-writer` 1.6.0) and fold the fixes into the existing `## [0.18.0]` CHANGELOG entry. Exception: any behaviour change to `skills/adaptive-engine/SKILL.md` (item 8) needs its own bump from 2.1.0, plus a CHANGELOG line.
4. Verify before pushing:
   - `markdownlint --config .markdownlint.json $(git diff --name-only main...HEAD -- '*.md')`
   - `git diff --check main...HEAD`
   - Re-run the grep checks listed under each item.
5. Commit with a `fix:` prefix. Push to the PR branch only when asked.

The repo has no test suite (`tests/` doesn't exist); markdownlint and the grep checks are the verification.

---

## Tracking checklist

### Important — fix before merge

- [x] **1. Orchestrator roll-up rule contradicts the agents, and environment-pending `PARTIAL` gets futile builder retries**
  - **Where:** `skills/feature-factory/SKILL.md` line 297 (`PARTIAL`: treat like `FAIL`), line 300 (`PENDING` bullet), line 309 (Mechanical AC roll-up rule, unchanged by this PR).
  - **Problem:** Line 309 still says any `pending` sub-check makes the criterion `PARTIAL`, overriding the validator's label. `agents/test-verifier.md` and `agents/validator.md` now say `PENDING` when no other relevant check passed. Line 297 then treats `PARTIAL` like `FAIL` and loops back to the builders up to 3 times, which the line 300 `PENDING` bullet forbids. The contract's own AC2 example (`docs/run-event-contract.md`, mock `PASS` + live `PENDING` → `PARTIAL`) and the `mock-without-provider` case in `docs/feature-factory-evaluation-set.md` would get 3 builder retries that can't help, then hit hard stop H5.
  - **Fix:**
    - Rewrite line 309 to match the agents' wording: `UNENFORCED` gate → `PARTIAL`; `synthetic`/`reused`/`not executed`/`pending` → `PARTIAL` when other relevant checks passed, otherwise `PENDING` or `UNCOVERED`; never `PASS`.
    - In the line 297 bullet, don't send a `PARTIAL` back to the builders when its only gap is an environment-dependent pending check; carry it to validation like `PENDING`.
    - Check `docs/autonomy-guide.md` line 39 (H5) and line 44, plus the hard-stop sentence in `skills/feature-factory/SKILL.md` (~line 516), for consistency with the result.
  - **Done when:** the roll-up wording in `skills/feature-factory/SKILL.md`, `agents/test-verifier.md` and `agents/validator.md` agrees, and the AC2 / `mock-without-provider` cases no longer cause a builder loop-back.
  - **Resolution:** Roll-up rule rewritten to the agents' wording (`UNENFORCED` → `PARTIAL`; marker sub-checks → `PARTIAL` when other checks passed, otherwise `PENDING`/`UNCOVERED`). Defined an "environment-pending `PARTIAL`": Step 5 carries it to validation like `PENDING`, with no builder retries. Step 6 doesn't send an environment-pending Critical to a builder either, which also covers the validator's Critical-on-`pending` rule; Loop points 4 and 5 now count only builder-fixable gaps. Also updated the hard-stop sentence, autonomy guide H5 and line 44, README line 141, diagram 04, and the `mock-without-provider` expected result. The validator now names the pending check and owner so the orchestrator can tell these cases apart.

- [x] **2. Installed skills can't reach the normative contract**
  - **Where:** `install.sh` line 15 (`ALL_MODULES=(agents skills templates hooks)`); links to `../../docs/run-event-contract.md` in `skills/feature-factory/SKILL.md` (lines 27, 488), `skills/loop-engine/SKILL.md` (line 129), `skills/graph-engine/SKILL.md` (line 115).
  - **Problem:** `docs/` isn't installed, so in a consuming project the link points at nothing. The contract is the only place the required fields and allowed values are defined (`final_verification_seq`, `history_coverage`, the `criteria_outcomes` shape, evidence `source` values, stage IDs). `agents/run-feedback-analyzer.md` reads those exact names, so orchestrators will invent their own. (`docs/autonomy-guide.md` is already linked this way, but this is a machine-read schema.)
  - **Fix (pick one, then apply everywhere):**
    - Preferred: move the contract into a shipped location, e.g. `skills/loop-engine/run-event-contract.md`, leave a short pointer at `docs/run-event-contract.md`, and update every link (`rg -n "run-event-contract" .`).
    - Or: add `docs` to the installed modules in `install.sh`, `install.ps1`, and check `claude_install.*`, `gemini_install.*`, `sync-devin.*`, `sync-github-copilot.*` so the relative link resolves after install.
  - **Done when:** the contract file is present at the linked path after running `./install.sh -p /tmp/ah-test` (or the equivalent sync), and `rg -n "run-event-contract" .` shows no broken relative links.
  - **Resolution:** Preferred option. Moved the contract with `git mv` to `skills/loop-engine/run-event-contract.md` and left a pointer at `docs/run-event-contract.md`. Updated every link: feature-factory, loop-engine, graph-engine, the loop and run-feedback guides, and diagram 04. Added a contract link to run-feedback Step 1 and a path reference in `run-feedback-analyzer`. Ran `./install.sh -p /tmp/ah-test` and confirmed the contract installs and resolves from feature-factory, graph-engine and run-feedback. A script check of all 11 relative links found 0 broken. Known limit: `sync-devin.*` and `sync-github-copilot.*` ship only the agents and `feature-factory/SKILL.md` (Devin flattens it into `.devin/workflows/`), so none of that skill's relative links resolve there. That was already true before this PR and was left unchanged.

- [x] **3. Orchestrator gate evidence goes stale on loop-back; resume is ambiguous**
  - **Where:** `skills/feature-factory/SKILL.md` line 288 (orchestrator gates run before `test-verifier`), line 298 (`FAIL` → re-run test-verifier), line 318 (Critical → re-run validator), line 569 (resume reads the highest-numbered file).
  - **Problem:** Orchestrator-owned gates run once. After a builder fix in Step 5 or Step 6, nothing re-runs them, so `06-orchestrator-evidence.md` can describe the pre-fix tree. Also, `06-orchestrator-evidence.md` is the highest-numbered file mid-Step 5, so resume could treat Step 5 as finished.
  - **Fix:**
    - Add one sentence: after any builder loop-back in Step 5 or Step 6, re-run the orchestrator-owned gates and overwrite or append to `06-orchestrator-evidence.md` before re-running test-verifier or validator.
    - Add one sentence to the resume paragraph (line 569): `06-orchestrator-evidence.md` without `07-validator.md` means Step 5 is incomplete; re-run the orchestrator gates and test-verifier, then validator.
  - **Done when:** both sentences are present and consistent with the artifact listing (line 562).
  - **Resolution:** Step 5 now re-runs the orchestrator-owned gates and negative controls after any Step 5/6 builder loop-back, and appends a new labelled section to `06-orchestrator-evidence.md`. The Step 6 Critical bullet re-runs them before the validator. The resume paragraph treats `06-orchestrator-evidence.md` without `07-validator.md` as an incomplete Step 5. The artifact listing mentions the appended sections. test-verifier and validator read the latest section.

### Minor — recommended

- [x] **4. Stale docs still describe `loop-state.jsonl` and the removed check**
  - **Where:** `diagrams/04-loop-framework.md` lines 7, 32, 96; `diagrams/07-run-feedback.md` line 19; `README.md` line 151 (lists "state-file honesty" and "every check a `grep`/count/diff").
  - **Fix:** Update to `run-events.jsonl` and the new check names (Event-log integrity, Acceptance outcome counts, Evidence-marker scan, Evidence sources, Timing and disposition, Run mix). `skills/feature-factory/SKILL.md` line 492 links the loop diagram as its visual overview.
  - **Done when:** `rg -n "loop-state" diagrams README.md` only returns lines that describe it as legacy, and `rg -n "state-file honesty" README.md` returns nothing.
  - **Resolution:** In diagram 04: added a v0.18.0 note, renamed the state node to `run-events.jsonl`, and rewrote "State persistence" with a parseable `run-events.jsonl` VERIFY example. In diagram 07, the artifacts node now shows `run-events.jsonl` and the check wording includes timestamp differences. README line 151 lists the new check names. Both done-when greps pass: the 3 remaining `loop-state` hits all describe it as legacy.

- [x] **5. Retroactive writes are no longer detectable**
  - **Where:** `skills/loop-engine/SKILL.md` line 133; `agents/run-feedback-analyzer.md` Event-log integrity row (line 36).
  - **Problem:** The timestamp-distinctness check was removed, and loop-engine now says equal timestamps aren't evidence. A log written after the fact still has a clean `seq` and matched pairs, so the original defect (six iterations sharing one timestamp) would pass.
  - **Fix:** Add a narrower mechanical signal to the Event-log integrity check, e.g. count loop `VERIFY` completions across different iterations of the same `loop_point` that share a timestamp, and `agent_started`/`agent_completed` pairs with zero elapsed time. Report the count; don't fail the run. Soften line 133 to say equal timestamps alone aren't proof, but clustered ones across iterations are a reported signal.
  - **Resolution:** The Event-log integrity check now also counts two signals and reports them without failing the run: VERIFY completions from different iterations of one `loop_point` that share a timestamp, and zero-elapsed `agent_started`/`agent_completed` pairs. Softened loop-engine line 133 as asked, and mirrored the signals in the contract's validation section, the run-feedback guide, and diagram 04.

- [x] **6. Parallel nodes can produce duplicate `seq` values**
  - **Where:** `templates/graph-template.md` line 93; `docs/run-event-contract.md` "Storage and compatibility" (one shared `seq`); `skills/graph-engine/SKILL.md` line 115.
  - **Problem:** Each parallel node appending to the shared file with one shared `seq` will race; `run-feedback-analyzer` reports duplicates as integrity defects.
  - **Fix:** Make the orchestrator the only writer: parallel nodes return their loop results and the orchestrator appends their events when each node returns. State this in the contract and the graph template/skill.
  - **Resolution:** The contract now has a single-writer rule and a "Parallel nodes" paragraph. Each node records its loop events with timestamps taken at each transition and returns them. The orchestrator appends them and assigns `seq` when the node returns. Relayed events keep their original timestamps, so they don't trip item 5's signal. The same rule is stated in the graph template, graph-engine, and loop-engine.

- [x] **7. "grep" dropped from the check description**
  - **Where:** `skills/run-feedback/SKILL.md` line 24 ("count, a timestamp difference, or a diff"); `docs/run-feedback-guide.md` line 19.
  - **Problem:** The orphan-code check is still a grep, and `agents/run-feedback-analyzer.md` line 23 still lists grep.
  - **Fix:** Use "grep, count, timestamp difference, or diff" in both places.
  - **Resolution:** Fixed in both places, plus diagram 07 and README line 151.

- [x] **8. adaptive-engine coverage claimed but not specified**
  - **Where:** `docs/run-event-contract.md` line 5 ("its adaptive-engine wrapper"); `skills/adaptive-engine/SKILL.md` (no event guidance).
  - **Fix (pick one):** Narrow the contract claim to the inner `feature-factory-chain` run (whose events land in `<project>/.claude/feature-factory/<feature-slug>/run-events.jsonl`), or add a short section to `skills/adaptive-engine/SKILL.md` saying where pre-gate/post-gate events go. If the skill changes, bump it from 2.1.0 and add a CHANGELOG line.
  - **Resolution:** Narrowed the claim. The contract now covers the inner `feature-factory-chain` run, whose events go to its own feature-factory `run-events.jsonl`, and says this version defines no pre-gate/post-gate events. `skills/adaptive-engine/SKILL.md` is unchanged, so it needs no version bump.

- [x] **9. Undefined cases in the contract**
  - **Where:** `docs/run-event-contract.md`, `skills/loop-engine/SKILL.md` line 131, `skills/feature-factory/SKILL.md` Step 5 and Batch mode.
  - **Fix each:**
    - Where `batch-control` stage events go: the per-feature `run-events.jsonl` or `_batch/<batch-slug>/`.
    - The `stage` value for `handoff_prepared` (likely `validation` or `handoff`).
    - Whether `NOT_APPLICABLE` counts as in scope for `PR_READY` (say "all in-scope criteria are `PASS` or `NOT_APPLICABLE`" if that's the intent).
    - loop-engine line 131 says criterion IDs are "grouped by their distinct outcome", but the contract and example use a list of `{criterion_id, outcome}` objects; align the wording.
    - Trivial-tier runs have no brief, so there's no gate-owner plan: say whether trivial runs have orchestrator-owned gates and where they're declared.
    - Optionally define the outcome ordering used by the Retry productivity check ("did outcomes improve").
  - **Resolution:** Covered all six:
    - Batch: added a contract "Batch runs" section. `batch-control` events go to `_batch/<batch-slug>/run-events.jsonl` with their own `run_id`/`seq`. Feature logs never use the stage. Batch mode references the section.
    - Stages: `handoff_prepared` uses `stage: validation`, before validation's `stage_completed`. Run-level events use `stage: run`.
    - `PR_READY` accepts `PASS` or `NOT_APPLICABLE` (with its reason).
    - loop-engine line 131 now describes the `{criterion_id, outcome}` list.
    - Trivial runs have no orchestrator-owned gates. test-verifier owns every gate, and one it can't run is `UNENFORCED`.
    - Retry productivity ranks outcomes `FAIL` = `UNCOVERED` < `PENDING` < `PARTIAL` < `PASS`.

- [x] **10. Historical inventory doesn't fit the hub's "generic only" rule**
  - **Where:** `docs/feature-factory-historical-inventory.md`; linked from `docs/feature-factory-evaluation-set.md` line 9 and the `## [0.18.0]` CHANGELOG entry.
  - **Problem:** A dated snapshot of two consuming projects' local run counts in a public repo. CLAUDE.md "What belongs here" asks for generic content only, and the numbers go stale. (BookBuilder is already named in `docs/config-gate-guide.md`, so it's not a new disclosure.)
  - **Fix:** Consider moving it to `llm-context/analysis/` and updating the link and CHANGELOG line, or keep it and note why in the PR description.
  - **Resolution:** Moved it to `llm-context/analysis/2026-12-12-feature-factory-historical-inventory.md`. That folder is gitignored, so the file stays local and is removed from the PR. Removed the evaluation-set link and the CHANGELOG mention instead of pointing them at an untracked file.

---

## Verification after fixes (at `413a646`)

| Check | Result |
|---|---|
| markdownlint on every changed `.md` file vs `main` | Pass |
| `git diff --check main...HEAD` | Pass |
| JSON/JSONL examples in the contract, `skills/loop-engine/SKILL.md`, and diagram 04 | All 11 parse |
| `./install.sh -p /tmp/ah-test` | Contract installed at `skills/loop-engine/run-event-contract.md`, and links from feature-factory, graph-engine and run-feedback resolve |
| Relative `run-event-contract` links | 11 checked, 0 broken |
| Item 4 and item 7 greps | Pass |
| Versions | Unchanged from this PR's bumps; fixes folded into `## [0.18.0]`; adaptive-engine untouched (2.1.0) |

## Review checks already run (at `7ba47e1`)

| Check | Result |
|---|---|
| markdownlint on the 19 changed files | Pass |
| `git diff --check main...HEAD` | Pass |
| JSON/JSONL examples in `docs/run-event-contract.md` and `skills/loop-engine/SKILL.md` | All parse |
| Version bumps vs CHANGELOG | Consistent |
