# Feature Factory Historical Artifact Inventory

**As of:** 2026-12-12
**Purpose:** Read-only inventory of what existing artifacts can and cannot support. This is descriptive evidence, not a controlled benchmark.

Only aggregate artifact counts and coarse configuration values are recorded here. No secrets, customer data, feature names, or run narratives are copied. The BookBuilder and Call List App state directories were read only.

| Project context | State dirs | `07-validator.md` | `08-feedback.md` | `loop-state.jsonl` | Parseable loop rows / field shapes | `run-events.jsonl` | Resolved config mix |
|---|---:|---:|---:|---:|---|---:|---|
| BookBuilder | 26 | 22 | 1 | 4 | 14 rows / 3 shapes | 0 | 8 configs: 8 backend-only; tier is trivial 1, standard 3, standard pending researcher confirmation 1, missing 3 |
| Call List App | 46 | 46 | 41 | 41 | 195 rows / 2 shapes | 0 | 46 configs: 36 full-stack and 10 missing shape; 36 standard and 10 missing tier |

## What is measurable

- Artifact availability, presence of validator/feedback/loop files, parseable legacy JSON-line counts, and coarse tier/shape values where resolved configs exist.
- The `loop-state.jsonl` files contain multiple field shapes; the inventory does not normalize their meanings or infer a unified retry history.
- Neither project has `run-events.jsonl`. Existing records therefore cannot provide complete run start/end intervals, stage durations, agent invocation durations, or human checkpoint waits.
- Call List App's resolved configs do not record `execution_mode`; its state directory inventory does not establish formal batch membership. Do not compare batch and one-off runs using directory count.
- Do not derive wall-clock feature lead time from loop-point timestamps. The files include mixed/legacy formats and some in-progress work, and are not a controlled sample.

This inventory is a historical readiness check only. It sets no speed target, outcome baseline, or benchmark claim. Future scorecards should report complete event coverage and sample mix before aggregating results.
