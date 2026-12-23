# Tier 0 has no brief, so the H3 scope check has nothing to compare

- Source: PR 19 review finding F3 (needs-triage); also tracked in tenant-hub `llm-context/plan/reduce-handholding-factory-workflow.md` section 4.
- Problem: a Tier 0 run skips Steps 2 and 3, so there is no brief whose file list the H3 path-prefix check can compare against. Builders scoped to code folders may also be unable to edit docs.
- Decide: how Tier 0 declares its scope (for example derive it from the researcher's section 2 file list or the diff) and whether a docs-capable builder is needed.
- Owed check: a Tier 0 run on a docs-only change completes with H3 enforced against a declared scope.
- Owner: the user.
