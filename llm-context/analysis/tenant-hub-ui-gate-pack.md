# Tenant-hub UI-gate opt-in pack (paste-ready for the tenant-hub builder)

Context: the hub decisions make the UI gate opt-in per repo (enforce only where a
ui-gate command is configured; warn-and-record elsewhere). Tenant-hub is the first
opt-in, but its side — config, gate script, login script — is not built yet
(hub placeholder `<ui-gate command>`, "set when the target repo's
`scripts/ui-gate/` lands"). Segment 2 hits this immediately: S04 is non-UI, but
S05 has five `[UI]` criteria, and S01 AC1–AC5 + S02 AC7 still owe retroactive
browser evidence. Without this pack, segment 2 either pauses on first use or
ends `NOT_READY` for the same reason segment 1 did.

One line to add to the hub paste before sending it (he has not pasted yet):
Step 0's config-validation table must cover the new `ui.*-command` keys, or a
placeholder gate command passes the config gate and only fails at Step 7.

---

## Paste to the tenant-hub builder

> Tenant-hub opts in to the feature-factory UI-validation gate. Build the repo
> side before segment 2 starts (S05 is the first `[UI]` story; S01/S02 owe
> retroactive evidence). Four pieces:
>
> **1. Config in `.agenthub-config.yaml`** — following the existing
> `*-command` naming so Step 0 validates them like `test.command`. Fill every
> command from `package.json` scripts that actually exist; if one doesn't
> exist yet, create the script in this change, don't invent a command string.
>
> ```yaml
> ui:
>   enforce: true            # opted in: gate failure blocks PR_READY
>   gate-command: <scripts/ui-gate entry, e.g. node scripts/ui-gate.mjs>
>   login-command: <headed login script, takes a role argument>
>   dev-server-command: <existing dev script, test-database env>
>   seed-command: <seed/reset for the test database>
>   trigger-paths: [app, components]   # app/api excluded by the hub rule
>   roles:
>     landlord: { auth-file: .auth/landlord.json, check-route: /properties }
>     tenant:   { auth-file: .auth/tenant.json,   check-route: /my-invoices }
>     staff:    { auth-file: .auth/staff.json,    check-route: /invoices }
> ```
>
> Roles come from the stories' UI-check tables (S01/S02 landlord, S05/S07/S08
> tenant, S08/S10/S11 staff). Preflight checks only the roles a story's
> criteria exercise. `.auth/` goes in `.gitignore` in the same commit, with a
> check that no `.auth/*.json` is tracked.
>
> **2. Login script.** Headed browser, role as argument. Opens the login page,
> waits while the user enters the email code themselves — the script and every
> agent never receive, type, or relay a code. After login it loads the role's
> check-route, confirms it did not redirect to login, then saves Playwright
> `storageState` to `.auth/<role>.json`. If the check-route still redirects,
> it saves nothing and says so.
>
> **3. Gate script** (`gate-command <run-dir>`, run from repo root). It reads
> the `[UI]` criteria from the run's `02-story.md` and the entries in
> `ui-results.json`, and checks, per criterion: an entry exists, status is
> pass, the named spec file and screenshot exist in the run directory, and the
> evidence is not stale — staleness means a UI trigger path changed since the
> spec ran (diff since the recorded tree state), not merely that a commit
> exists; the feature's own batch commit must not stale its own evidence. It
> writes `ui-gate-result.md` in the run directory (per-criterion verdicts;
> `08-feedback.md` only summarises it) and exits:
> `0` pass · `2` missing evidence (loop back to builder) · `3` assertion
> failure recorded (loop back like a validator Important) · `4`
> auth/environment pending (no builder loop; criteria `PENDING`, run
> `NOT_READY`, resume instructions name the login command). The exit code is
> how the orchestrator classifies the failure — printed prose alone is not.
>
> **4. Seed fixtures on the test database only** — never the shared database.
> Deterministic names so specs are stable across runs: one building with a
> code, one unit, one active lease with a payment reference, one issued
> invoice with a balance (plus a settled one for S05's past-invoices group).
> Screenshots must never contain real tenant data; if a spec needs data the
> seed doesn't have, extend the seed, don't point at real records. The builder
> starts the dev server and runs the seed via the configured commands — that
> ownership is part of this change, not improvised per run.
>
> **Acceptance checks for the gate itself** (negative controls, in tests):
> missing screenshot → exit 2; a recorded assertion failure → exit 3; expired
> auth (check-route redirects) → exit 4; UI path changed after the spec run →
> stale, exit 2; a diff touching only `app/api/` with no `[UI]` criteria does
> not trigger the gate; the feature's own commit after the spec run does not
> stale passing evidence.
>
> **Retroactive run:** once the above lands, produce the owed evidence for
> S01 AC1–AC5 and S02 AC7 (landlord role; routes `/properties` and the lease
> page) and record it against those features' carry-forward items, so their
> `NOT_READY` UI item closes before segment 2 rather than trailing it.

## Open items this does not decide

- Whether "staff" is the manager role or a distinct account in tenant-hub —
  builder confirms against the auth model; the config role name follows that.
- Session lifetime: unknown until first expiry. The pause-and-relogin path
  covers it; if expiry is frequent, revisit then, not pre-emptively.
- January sequencing (pull S13+S06 forward vs manual send) is still
  undecided; restarting at S04 in story order defaults to manual.
