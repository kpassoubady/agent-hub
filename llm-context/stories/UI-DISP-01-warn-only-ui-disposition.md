---
id: UI-DISP-01
title: Give warn-only UI criteria a visible non-PASS outcome
status: ready
source: llm-context/issues/20261216-pr-15-review.md
depends-on: [PR 15 (feat: opt-in UI validation gate in feature-factory)]
---
# UI-DISP-01: Give warn-only UI criteria a visible non-PASS outcome

## Why

PR 15 adds the UI validation gate to `feature-factory` Step 6. In repos that
do not set `ui-gate.command`, the gate only warns. A `[UI]` criterion can then
reach `PASS` on unit tests or code reading alone. That breaks the mechanical
roll-up rule (only the spec run counts for `[UI]`) and lets `PR_READY` overstate
what was verified.

Warn-only is intended: it is the opt-in rollout. The gap is the outcome, not
the mode.

## What it does

For repos in warn-only mode, a `[UI]` criterion with no passing spec run
(`ui-results.json` entry with a spec and screenshot) gets a visible non-PASS
outcome, `UI_UNVERIFIED`, instead of `PASS`. It is shown in `07-validator.md`,
`ui-gate-result.md`, and the Checkpoint 3 summary. It does not block the run.

`PENDING` is not reused, because `PENDING` means a named external environment
and owner are waiting.

## Done when

- `test-verifier`, `validator`, and feature-factory Step 6/7 treat a `[UI]`
  criterion without an enforced-gate spec run as `UI_UNVERIFIED` in warn-only
  mode, and never as `PASS`.
- The mechanical roll-up rule in `skills/feature-factory/SKILL.md` names
  `UI_UNVERIFIED` alongside `PENDING` and `UNCOVERED`.
- `skills/run-feedback` counts `UI_UNVERIFIED` as an acceptance outcome.
- Negative control: a warn-only run whose only evidence for a `[UI]` criterion
  is a unit test ends with `UI_UNVERIFIED`, not `PASS`.
- `CHANGELOG.md` entry and agent/skill version bumps.

## Out of scope

- Flipping tenant-hub to enforce mode. Tracked in
  `llm-context/todos/20261216-tenant-hub-ui-gate-enforce.md`.
- Changing enforced-mode behavior.

## Notes

Gap from PR 15 review, finding F1 (Important).
Related: `skills/feature-factory/SKILL.md` Step 6 (UI validation),
`docs/autonomy-guide.md` (UI gate paragraph).
