# Flip tenant-hub UI gate to enforce mode

Date: 2026-12-16. Source: PR 15 review, finding F1 (gap resolved as story `UI-DISP-01`).
Story: `UI-DISP-01` (warn-only disposition; this todo is the tenant-hub side).
Owner: TBD (tenant-hub builder).
Pack: `llm-context/analysis/tenant-hub-ui-gate-pack.md`.

## What is owed

Tenant-hub stays warn-only until its ui-gate pack lands. The pack covers the
`ui:` config, the login script, the gate script with exit codes 0/2/3/4, the
test-database seed, and the retroactive S01 AC1–AC5 and S02 AC7 evidence.

## Done when

- The pack's four pieces and its negative controls are in tenant-hub, and the
  Step 0 config table validates the new `ui.*-command` keys.
- Retroactive evidence for S01 AC1–AC5 and S02 AC7 is recorded.
- `ui.enforce: true` is set in tenant-hub `.agenthub-config.yaml`.
- Until then, `[UI]` criteria in tenant-hub are reported as `UI_UNVERIFIED`
  (see `UI-DISP-01`), not `PASS`.
