# Consolidate markdownlint ignore config (PR 16 F2)

Date: 2026-12-16. Source: PR 16 review, finding F2 (Minor).
Review: `llm-context/done/20261216-pr-16-review.md`.
Story: none. Owner: TBD.

## What is owed

PR 16 adds `.markdownlint-cli2.jsonc` next to `.markdownlint.json`, which CLAUDE.md names as the governing lint config. Ignore patterns now live in three places: `.markdownlintignore`, the cli2 config, and the classic `.markdownlint.json`.

## Done when

- One lint config carries the ignore list, and `.markdownlintignore` and the duplicate cli2 file are removed or made to agree.
- `markdownlint-cli2 "**/*.md" "#node_modules"` still reports 0 issues.
- CLAUDE.md's "Formatting conventions" section names the config that is actually used.
