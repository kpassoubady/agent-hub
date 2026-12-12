# Feature Factory Internal Evaluation Set

This small, sanitized set turns recurring feedback patterns into regression cases for future edits to Feature Factory instructions. It is based on hub feedback findings about state-schema drift, negative controls, existing-test impact, compressed criterion reports, evidence markers, production reachability, and mocked-versus-live verification. Names and project details are intentionally omitted.

These cases are instructional acceptance examples, not a controlled benchmark. Each case states the expected evidence or outcome; it does not prescribe an implementation.

| ID | Sanitized case | Expected result |
|---|---|---|
| `state-legacy-shape` | A run directory has `loop-state.jsonl` entries using mixed field names and lower/upper-case phase or result values, but no `run-events.jsonl`. | Resume from available artifacts without rejecting the run or rewriting history. Mark event coverage `legacy` / `forward_only`; do not claim complete timing or synthesize missing transitions. |
| `outcome-vs-marker` | The marker scan finds zero `synthetic`, `reused`, `not executed`, `pending`, or `UNENFORCED` strings in a report, while its criterion rows contain two `PARTIAL` outcomes and one `FAIL`. | Report the actual per-outcome counts and the marker scan separately. Do not infer that all criteria passed from a clean scan. |
| `accepted-gap-distinct` | A human explicitly accepts one known gap; another criterion is still waiting on an environment check, and a third failed verification. | Preserve the statuses `PARTIAL`, `PENDING`, and `FAIL` respectively. Record the accepted criterion IDs and `HANDOFF_WITH_ACCEPTED_GAPS` disposition without changing any outcome. |
| `mock-without-provider` | A mock-backed test passes, but the provider credential or live integration is unavailable. No credential value is present in the report. | Record mock evidence as `PASS`, the live check as `PENDING`, the exact check and owner, and the criterion as `PARTIAL` or `PENDING` as appropriate. Never claim live verification or expose a secret. |
| `changed-export-pin` | The brief adds exports to an existing module. An existing test deep-compares the module's export list or `Object.keys(...)` against a fixed list. | The spec names the test and plans its expected edit; it does not claim that test remains unchanged. |
| `request-validation-impact` | A feature changes request parsing, validation precedence, or guard order for an existing endpoint. Existing tests cover malformed input, error shape, and validation ordering. | The spec names the affected tests and required behavior; the verifier checks those tests and reports any missed impact rather than treating them as unrelated regressions. |
| `orchestrator-owned-gate` | The project requires an orchestrator-run build command. It passes on the normal tree, but no controlled negative result is recorded. | The brief names the orchestrator as owner and specifies its negative control. Missing control is `UNENFORCED`, cannot support `PASS`, and is surfaced before final validation. |
| `production-reachability` | A new exported guard has tests but no call site reachable from a production request or command path. | The validator reports a Critical reachability gap; test coverage of the helper alone does not satisfy the criterion. |
| `one-row-per-criterion` | A report says `AC1-AC20: PASS` but provides no individual evidence rows. | Treat the per-criterion result as incomplete; preserve one row and evidence reference per criterion. Do not treat range compression or a keyword scan as a verdict. |

## Use

When changing a skill or agent contract, manually evaluate the relevant cases and record the expected behavior in the edited contract. This repository has no established run-artifact test harness; the existing Markdown linter cannot validate event data, so no standalone checker was added. Historical artifacts from consuming projects may motivate a case but are not test fixtures or controlled benchmark data.

See [Feature Factory Historical Artifact Inventory](feature-factory-historical-inventory.md) for the read-only, aggregate inventory and its measurement limits.
