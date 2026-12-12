# Test Tiering

Feature Factory can run a fast test suite on every verification pass and reserve slow tests for features whose acceptance or regression coverage needs them. This is a project-configured split, not a guess made from test names or elapsed time.

## Config

When enabling tiers, set `test.command` to the complete suite. Add `fast-command` and `slow-command` together only after the project has an explicit split:

```yaml
test:
  folders: [tests]
  acceptance-framework: pytest
  command: "pytest -q -m ''"
  fast-command: "pytest -q -m 'not slow'"
  slow-command: "pytest -q -m slow"
```

For a Vitest project that puts slow tests under `__tests__/slow/`, the equivalent config can be:

```yaml
test:
  folders: [__tests__]
  acceptance-framework: vitest
  command: "npx vitest run"
  fast-command: "npx vitest run --exclude '**/__tests__/slow/**'"
  slow-command: "npx vitest run __tests__/slow"
```

The exact commands depend on the test framework. For pytest, markers such as `@pytest.mark.slow` are a simple option. For Vitest, check the selected files with `vitest list` before adopting the pair. Jest and Playwright have their own supported project, directory, or test-name selectors; do not copy a command from another repository without checking the local config and test runner. When the runner's default excludes slow tests, explicitly configure `test.command` to select the full suite before adopting the tier pair.

The config gate checks that both tier commands resolve and rejects a half-configured pair. It does not prove that the commands partition the suite correctly; the project owner is responsible for making the fast and slow selections complete, intentional, and documented. With tiers enabled, keep `test.command` as the full-suite command for CI, release checks, or an explicit full run.

## Selection

Builders run tests scoped to their changed files rather than repeating a broad command that the verifier will run after fan-in. With the tier pair configured, they leave complete fast/slow suite runs to test-verifier, which runs the fast suite once and adds only relevant slow coverage. Feature Factory:

1. Confirms each criterion's test is selected by a tier command; runs it directly only if the configured selector omits it or the test is needed to diagnose a failure.
2. Runs `test.fast-command` once on the final tree during every verification pass.
3. Runs the narrowest relevant slow tests when the approved brief or the project's test strategy maps a criterion or changed area to slow coverage. If that mapping is uncertain, run the slow suite.
4. Skips `test.command` during the ordinary feature pass unless a full-suite gate is explicitly required; do not run the same full suite again after the tier commands.

Without both tier commands, the existing behavior is unchanged: run `test.command` on each verification pass and do not infer whether its selection includes slow tests. On a fix re-run, repeat the suite(s) required by the active mode (`test.fast-command` when tiered, otherwise `test.command`) and tests whose implementation, test harness, or shared dependency changed. Rerun slow tests when their mapped scope changed or they previously failed for a relevant reason.

A slow suite skipped for an unrelated feature is reported as `NOT_RUN`, not `PASS`. A criterion that depends on a skipped slow check remains open. Never lower a criterion's test tier to make the run faster; missing infrastructure is `PENDING` or `PARTIAL` under the normal evidence rules.

## What belongs in each tier

- **Fast:** deterministic unit and small integration tests that run without expensive external services or full application builds.
- **Slow:** browser journeys, full pipeline or artifact builds, real database/service integration, and other tests whose runtime or infrastructure cost is materially higher.
- **Neither tier by convenience:** flaky, failing, or low-value tests are not automatically slow. Fix or quarantine them under the project's normal policy rather than hiding them from the always-run suite.

Tag by test cost and dependencies, then document which feature areas require each slow group. For large slow suites, expose narrow selectors by area so a feature can run the relevant slice instead of every slow test.

## BookBuilder example

BookBuilder uses pytest markers: its default `pytest` run excludes `slow`, `pytest -m slow` selects slow tests, and `pytest -m ""` runs the full suite. `tests/test_golden_builtins.py` and the real Chromium/PDF/EPUB build checks are examples of expensive coverage. Its `dev/test-strategy.md` documents the categorization and measured durations.

## Before adopting the split

1. Inventory tests by runtime and dependencies; record a baseline with the runner's duration report (for pytest, `--durations=20` is a useful starting point).
2. Mark or group only the tests that need expensive infrastructure or full-flow execution.
3. Verify the fast command selects the complete quick suite and the slow command selects the intended slow coverage.
4. Run the full `test.command` once to prove the combined classification has not accidentally omitted tests.
5. Recheck the duration report after a few feature runs; move a test only when evidence supports the change. Capture timing from the normal run rather than launching a second full suite just to profile it.
