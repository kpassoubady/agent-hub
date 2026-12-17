# Feature Factory Improvement Roadmap

**Status:** Proposal
**Updated:** 2026-12-12
**Scope:** Improve the time from an approved feature idea to a verified, PR-ready change without weakening correctness or human control.

## Recommendation

The factory already has substantial orchestration: a seven-agent chain, trivial-feature fast path, config and environment gates, conditional backend/frontend parallelism, mechanical acceptance checks, resumable retries, autonomy levels, batch execution, and a mechanical run-feedback scorecard. The next gains should come from making that machinery more measurable and preventing late rework before adding more agents or increasing autonomy.

Prioritize in this order:

1. Measure end-to-end lead time and turn real run failures into a small regression-evaluation set.
2. Make run state and verification evidence consistent and mechanically checkable; move recurring regression checks earlier into the brief.
3. Pilot faster, risk-based verification while retaining the existing final acceptance and validator gates.
4. Improve roadmap slicing, then test bounded parallel execution for independent features in isolated worktrees.
5. Add an opt-in delivery bridge only after the quality and throughput changes are proven.

## Current baseline

| Capability | Current behavior | Value and remaining limit |
|---|---|---|
| Feature workflow | Research → story → spec → backend/frontend build → test verification → validation | Clear handoffs and explicit acceptance criteria; standard features incur multiple planning stages and checkpoints. |
| Complexity routing | Researcher can suggest a trivial fast path that skips story-writer and spec-writer | Avoids heavyweight planning for a narrow change while retaining verification; the path is intentionally limited to low-risk work. |
| Project readiness | Blocking config gate validates scope and commands; environment preflight surfaces missing tools early | Prevents invalid assumptions and late setup surprises; project discovery and feature research still repeat across batch items. |
| Build parallelism | Backend and frontend can run in parallel when the API contract is high-confidence | Speeds up one feature; low-confidence contracts remain sequential, and multiple roadmap features still share one working tree. |
| Quality and recovery | Negative controls, per-criterion verdicts, a read-only validator, bounded retry loops, and persisted state | Strong safety posture; recent feedback shows evidence and state-contract gaps are sometimes found late by the validator. |
| Autonomy and batch | Guided/autonomous checkpoints; resumable batch segments with local commits and dependency notes | Reduces repeated approvals and supports long roadmaps; features execute sequentially and handoff still stops before remote PR creation. |
| Learning | Mechanical scorecard at handoff; findings can be filed to the hub feedback inbox | Captures run evidence; scorecards are not yet a longitudinal measure of lead time, throughput, or rework. |

## Evidence and constraints

The evidence now covers the hub plus two consuming projects. It is still observational, not a controlled comparison: BookBuilder's artifacts span multiple workflow versions, and Call List App's runs are mostly one project's autonomous full-stack features.

### Hub feedback

The hub's `llm-context/feedback/inbox/` contains eight recent Tenant Hub feature-run reports from one 15-feature batch. Treat them as useful failure signals, not proof of overall frequency:

- Loop-state fields and result vocabularies drifted across runs, limiting reliable resume and trend analysis. Several reports repeat this schema gap.
- Missing negative controls for structural checks, empty-output shell commands, and an orchestrator-owned build gate were caught late by the validator, even though the current design already requires strong verification.
- Briefs sometimes predicted that existing tests would remain unchanged when the feature altered exports or request-validation behavior. Neighboring features in the same batch surfaced this regression class more than once.
- Large per-acceptance-criterion reports create pressure to compress evidence; range summaries can make mechanical roll-up checks vacuous.

### BookBuilder

- The project has 26 feature-factory state directories, but only four contain `loop-state.jsonl` and one contains `08-feedback.md`. Many directories use older or partial artifact shapes, so they are valuable qualitative evidence but not a consistent time-series.
- The SVG detection/cache run had 161 new tests and 14 negative controls, yet its validator still marked several criteria `PARTIAL`: some implementation paths had no production caller, and some tests/guards remained vacuous or uncontrolled. It also surfaced docs-sync work and a stale lint baseline. This is evidence that test volume alone is not a reliable measure of a shippable feature.
- The current `no-svg-processing-flag` snapshot reports `0 flagged` for its AC-roll-up marker scan while its validator records multiple `PARTIAL` criteria. These are different signals: evidence-marker integrity must not stand in for the actual PASS/PARTIAL/FAIL distribution. This snapshot is in a dirty working tree and is qualitative evidence, not a completed-run benchmark.
- BookBuilder has project-specific finishing steps: `/ship-feature` runs docs-sync and a fast pytest pass; a separate `/bookbuilder-loop` describes broader pytest, lint/typecheck, build, and doctor checks. The execution relationship between those two documents is not explicit in the wrapper, which makes a clear, verifiable post-factory extension point more useful than a generic PR bot.
- A few complex runs add a bounded spike or diagnosis artifact before continuing. That supports using adaptive pre-gates for uncertainty, rather than making every feature pay for an extra planning agent.

### Call List App

- The project has 46 feature-factory state directories. All 46 include a resolved config and backend/frontend contract-check artifact; 41 include both a loop log and run scorecard. This is strong evidence that config binding and per-feature builder parallelism are practical in a full-stack Next.js/Cloudflare project.
- Its config uses `autonomy: autonomous` and `parallel-builders: auto`. One representative scorecard records 7/7 acceptance criteria, 2/2 controlled gates, all five loop points converging on their first iteration, and no validator Critical/Important findings. That demonstrates a successful low-rework path, but it is not a cycle-time measure.
- Five loop logs record a `PARTIAL` verification outcome. Other reports also preserve `PARTIAL` when tests are mocked or important runtime behavior remains unverified: examples include live Twilio/CRM/Stripe integrations, Cloudflare Worker/D1 preview behavior, database cutover, concurrency, and route-level telemetry. These are not one failure class; some are missing environments and some are uncovered behavior.
- The project context says the initial greenfield app was built directly, not by feature-factory. Treat these as subsequent feature runs, not evidence that the factory bootstrapped the product.
- The inventory did not contain `_batch` manifests. Do not infer that 46 feature runs validate the factory's formal batch mode or whole-feature parallel execution.

### Implications

Across projects, the strongest near-term opportunity is to preserve the existing verification bar while making evidence and environment limits explicit earlier. The projects already demonstrate useful project-local extensions and per-feature parallelism; the next experiment should measure whether those patterns reduce elapsed delivery time, rather than add another generic orchestration layer. Run artifacts inspected: `bookbuilder/.claude/commands/ship-feature.md`, `bookbuilder/.claude/skills/bookbuilder-loop/SKILL.md`, `bookbuilder/.claude/feature-factory/svg-detection-and-caching/07-validator.md`, `bookbuilder/.claude/feature-factory/no-svg-processing-flag/08-feedback.md`, `call-list-app/.agenthub-config.yaml`, `call-list-app/.claude/feature-factory/add-configurable-per-campaign-call-outco/08-feedback.md`, and `call-list-app/.claude/feature-factory/add-database-adapter-and-tenant-d1-to-su/07-validator.md`.

## Roadmap

### Now — establish a trustworthy baseline

**Goal:** Find which parts of a run consume time and cause rework before optimizing them.

- Extend the existing run scorecard with timestamps for stage start/end, time blocked on a human, retry count by stage, verification duration, and final disposition. Keep active agent time separate from human wait time.
- Reconstruct what can be measured from Call List App's 41 scorecards and loop logs, but do not infer wall-clock feature lead time from loop-point timestamps alone. Start capturing complete run start/end and human-wait intervals going forward.
- Report results separately by complexity tier, project shape, and formal batch versus one-off runs. Do not compare trivial and standard features as if they were equivalent.
- Seed a small internal evaluation set from actual feedback findings: schema drift, missing gate controls, impacted existing tests, evidence compression, production reachability, and mocked-versus-live integration claims. Make each case unambiguous and retain the expected evidence or outcome.
- Use the internal cases to compare changes to agent instructions and orchestration. External coding benchmarks can provide context, but should not be the release gate for this workflow.

**Exit condition:** A handoff can show a baseline for time-to-PR-ready, time spent waiting, retries, and quality outcomes, with sample size and feature mix visible. The baseline explicitly distinguishes older/missing artifacts from failed runs. Do not set numeric speed targets until comparable runs establish the baseline.

### Next — remove late rework at the source

**Goal:** Catch predictable gaps in the brief and run artifacts before they become validator findings or human interruptions.

- Define one versioned run-state contract for phase identity, event type, outcome, iteration, timestamp, and acceptance criteria met/failed. Keep distinct concepts distinct: a waiting branch, a human-accepted gap, and a failed verification are not interchangeable outcomes.
- Add a lightweight deterministic checker for required state fields, valid transitions, and complete acceptance-criterion evidence. Keep the existing Markdown reports readable; avoid maintaining two independently authored sources of truth.
- Require the spec to classify existing tests for changed interfaces and modules: request parsing/guard order, exported APIs, and other behavior the feature changes. Name tests expected to change in the file plan rather than claiming they remain unchanged.
- Give every verification gate an explicit owner and evidence plan, including gates run by the orchestrator. A passing gate must record how it was shown to fail; the checker should flag missing evidence before the validator stage.
- Preserve one inspectable verdict and evidence reference per acceptance criterion. Report the actual `PASS`/`PARTIAL`/`FAIL` distribution separately from evidence-marker checks; a clean keyword scan is not a completion result. If concise summaries are needed, generate them from the detailed record rather than replacing the record with a range of IDs.
- Extend preflight from "is the CLI installed?" to "can this feature's required verification actually run?" Identify local database/Worker requirements, preview services, provider credentials, and other declared integrations without printing secret values. Label mocked/local checks separately from live or platform-preview checks.
- Let the spec distinguish `code-verified` from `environment-verified` acceptance. If a provider or production-like environment is unavailable, preserve `PARTIAL` with the exact pending check and handoff owner instead of treating a mock as live evidence or blocking unrelated local work.
- For high-uncertainty features, use the existing adaptive-engine pre-gate or a bounded spike/diagnosis artifact to resolve the specific unknown before the full chain; do not insert that cost into every feature.

**Exit condition:** On the internal evaluation set, the checker catches malformed or incomplete run records, the brief identifies relevant existing tests and gate owners before builders start, and environment-dependent criteria are classified before implementation. Keep the current validator and negative-control requirements in place.

### Then — shorten the build/verify feedback loop

**Goal:** Get useful test failures to the builder sooner without trading away the final evidence bar.

- Pilot an impact map from the research/spec file plan to likely existing tests and fast checks. Builders run the relevant fast checks while implementing; the final verifier still runs the feature's acceptance checks and the configured full validation required by the project.
- Separate fast feedback (focused unit/API/component checks) from final integration checks. Select commands from validated project configuration; do not guess a test command or silently treat a skipped suite as passing.
- Measure the time saved and any failures missed by the fast tier. Retain broad final checks where the project supports them, and expand selective testing only when evidence shows the mapping is reliable.
- For batch runs, evaluate whether project discovery and environment facts can be reused safely. Any cache must be keyed to the relevant config and repository revision and invalidated when those inputs change.

**Exit condition:** The pilot reduces verification latency or builder round trips on comparable features without increasing escaped defects, false passes, or accepted evidence gaps.

### Later — increase roadmap throughput safely

**Goal:** Reduce the serial bottleneck across a roadmap, not just within one feature.

- Add a roadmap-readiness pass before the batch approval: express feature outcomes, acceptance boundaries, dependencies, and likely file/API overlap. Split oversized epics into independently verifiable vertical slices; keep the existing seven-agent chain as the execution unit.
- Represent dependencies as a validated graph instead of relying only on list order and optional `depends-on` annotations. Report cycles, unresolved prerequisites, and overlapping ownership before execution.
- Prototype parallel execution only for independent features, each in an isolated worktree. Keep the current sequential mode as the default until the pilot demonstrates safe integration.
- Require an integration step after parallel work: merge completed feature branches into the batch branch, run the appropriate cross-feature checks, and stop for human input on conflicts or contract changes. Limit concurrency rather than maximizing agent count.

**Exit condition:** A small pilot improves roadmap throughput without increasing merge conflicts, blocked downstream features, integration failures, or manual reconciliation time.

### Later — close the delivery handoff

**Goal:** Let consuming projects add their real release checks without forking or bloating the generic factory.

- Define an explicit post-factory extension contract for project-local steps such as docs-sync, domain-specific quality loops, local Worker/DB previews, and provider sandbox checks. Report each result with its command, evidence, and `passed | pending | not applicable` status.
- Use BookBuilder's `/ship-feature` plus `/bookbuilder-loop` as a reference, while making the invocation relationship explicit so the documented deeper test/lint/build/doctor pass cannot be mistaken for the wrapper's current fast pytest step.
- Keep a concise PR-ready handoff with the change summary, acceptance evidence, test commands/results, unresolved risks, and local commit/branch. Leave issue creation, remote writes, merge, and deployment opt-in and human-controlled.
- Keep project-specific checks in the consuming project; the hub should define the seam and contracts, not hard-code BookBuilder or Cloudflare commands.

**Exit condition:** A consuming project can add its docs and environment-specific checks without duplicating the factory chain, and the final handoff clearly distinguishes code verification from release-environment verification.

## Success measures

Track a balanced set; a lower agent count or shorter prompt is not itself success.

| Measure | What it answers |
|---|---|
| Median and p90 time to PR-ready | Did the feature reach a reviewable, verified change faster? |
| Active execution time vs. human wait time | Is the bottleneck orchestration, tools/tests, or approval latency? |
| Retry and rework rate by stage | Did shift-left checks reduce avoidable rebuilds and validator-stage surprises? |
| Acceptance outcome and evidence completeness | How many criteria are `PASS`, `PARTIAL`, or `FAIL`, and are the passing criteria backed by fresh, enforceable evidence? |
| Post-merge regressions, reversions, or hotfixes where known | Did speed improve without reducing delivery stability? |
| Parallel integration cost | Did concurrent work save time after merge and reconciliation overhead? |

Report counts and feature mix alongside each measure. Do not relax a hard stop or redefine a partial result as complete to improve a speed metric.

## Deliberately defer

- Adding more agents or a second planning graph before measuring the current chain.
- Raising default autonomy or removing the final human review to improve apparent throughput.
- Parallelizing features in the shared working tree.
- Running browser or full end-to-end tests for every feature regardless of scope.
- Making a generic GitHub issue/PR adapter the first delivery integration; validate project-local postflight needs before adding remote-write automation.
- Treating a public benchmark score as a proxy for real product delivery.

## Research references

- [Anthropic: Building effective AI agents](https://www.anthropic.com/research/building-effective-agents) — prefer the simplest workflow that meets the task; agentic complexity can add latency and cost.
- [Anthropic: Demystifying evals for AI agents](https://www.anthropic.com/research/demystifying-evals-for-ai-agents) — start early with real failures and clear pass/fail criteria; a small useful eval set is better than waiting for a large benchmark.
- [Anthropic: Effective harnesses for long-running agents](https://www.anthropic.com/research/effective-harnesses-for-long-running-agents) — persist incremental progress and explicit handoff artifacts across sessions.
- [Claude Code: Run agents in parallel](https://code.claude.com/docs/en/agents) — parallel workers fit independent tasks; they are not a reason to parallelize dependent work.
- [GitHub Copilot: Best practices for coding-agent tasks](https://docs.github.com/en/copilot/tutorials/cloud-agent/get-the-best-results) — well-scoped tasks, explicit acceptance criteria, repository instructions, and a working build/test environment improve results.
- [DORA: 2025 State of AI-assisted Software Development](https://dora.dev/research/2025/dora-report/) and [DORA delivery metrics](https://dora.dev/guides/dora-metrics/) — assess throughput and stability together; local AI speedups do not guarantee better delivery outcomes.
- [OpenAI: Why SWE-bench Verified is no longer a reliable frontier measure](https://openai.com/index/why-we-no-longer-evaluate-swe-bench-verified/) — use external benchmarks cautiously when task quality or contamination can distort results.

## Local references

- [Feature Factory workflow](../../skills/feature-factory/SKILL.md)
- [Autonomy and batch guide](../../docs/autonomy-guide.md)
- [Run-feedback scorecard](../../skills/run-feedback/SKILL.md)
- [Loop state contract](../../skills/loop-engine/SKILL.md)
- [Recent run feedback](../feedback/inbox/)
