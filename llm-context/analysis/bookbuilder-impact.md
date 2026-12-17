# Will the Hub Agents Simplify Bookbuilder's Roadmap?

**Question asked:** Does the agent hub (see [00-agent-hub-plan.md](../plan/00-agent-hub-plan.md)) actually help bookbuilder ship the roadmap at [bookbuilder/llm-context/roadmap/roadmap-1.md](/Users/kangs/code/github/bookbuilder/llm-context/roadmap/roadmap-1.md)?

**Short answer:** Yes — strongly. Bookbuilder's roadmap is exactly the shape the 7-agent factory was designed for: many medium-sized features, each with a clear backend/frontend split, that need disciplined story → spec → build → verify cycles. Without the chain, the roadmap is 24 months of vibe-coding risk. With it, each feature becomes a repeatable assembly line.

---

## What bookbuilder is becoming

Today: a Python CLI that converts Markdown into books.
Tomorrow (per the roadmap): a programmable publishing platform with a plugin SDK, web UI, AI content layer, marketplace, publishing integrations, storefront, analytics.

The roadmap lists ~15 major initiatives in 24 months. That cadence — one substantial feature every ~5–7 weeks — is exactly where the factory chain pays off.

---

## Mapping roadmap items to hub agents

| Roadmap item | Hub agents that apply | Why it helps |
|---|---|---|
| **1. Plugin SDK & Runtime** | researcher → story-writer → spec-writer → backend-builder → test-verifier → validator | This is a contract-design feature. Getting the manifest, hook signatures, and sandbox boundaries wrong is unrecoverable — every plugin author would be affected. Spec-writer + validator catch shape mistakes at the brief, not after 10 plugins ship. |
| **2. Visual Studio / Web App** | Full chain incl. frontend-builder | The roadmap names the exact split (Python API + React/Next.js) the agents are built for. Backend-builder owns the API; frontend-builder consumes that contract. No accidental coupling. |
| **3. Unified AST Pipeline** | researcher → spec-writer → backend-builder → validator | Mostly a refactor with high blast radius (every output format touches it). Researcher maps existing transforms first; validator catches scope drift. |
| **4. Theme & Template Marketplace** | spec-writer + backend/frontend chain | Marketplace = storage + listing UI + auth + payment. Three vertical slices; each runs the chain once. |
| **5. AI Content Layer** (summaries, glossary, quizzes, translation, etc.) | Full chain, *one feature at a time* | Each AI sub-feature is its own user story. Without the chain, the temptation is to ship them as one mega-PR. With it, they get individual specs and acceptance tests. |
| **6. One-Click Publishing Integrations** (KDP, Apple Books, etc.) | Full chain — *repeated per integration* | Identical shape: OAuth + metadata mapping + upload + status polling. The chain becomes a literal template; 8 integrations done with the same workflow. |
| **7. Direct Sales Storefront** | Full chain | Payment flows are exactly where tenant-isolation and security checks slip. Validator's security pass is critical. |
| **8. Collaborative Authoring** | Full chain | Comments, suggestions, review workflows — classic full-stack features. |
| **9. Developer Marketplace & Public APIs** | spec-writer + backend-builder | API surface needs careful spec work. Spec-writer forces contract decisions before code. |
| **10. Analytics & Reader Intelligence** | researcher + spec-writer + backend-builder | Schema decisions made early save schema migrations later. |
| **Accessibility engine** | researcher + spec-writer + test-verifier | WCAG criteria *are* acceptance criteria. Test-verifier maps perfectly. |
| **Localization pipeline** | researcher + backend-builder + test-verifier | i18n changes touch every output. Researcher maps the blast radius first. |
| **Audiobook pipeline** | Full chain | Another vertical slice, same shape. |
| **Hooks: pre-commit secrets block, post-merge doc-writer** | hub `hooks/` directory + doc-writer agent | Bookbuilder ships secrets risk grows once payment, OAuth, and analytics arrive. Hub's `block-secrets.sh` ships day one. |
| **PRs and reviews as the project grows** | pr-reviewer, test-generator, refactor-tracker | Bookbuilder will accumulate >500-line files as it platformizes. Refactor-tracker catches them before they ossify. |

---

## Concrete advantages

### 1. Catches contract mistakes at the brief, not after 10 plugins ship

The Plugin SDK is the single highest-leverage item on the roadmap. It's also the most expensive to get wrong — every plugin author downstream depends on the manifest, lifecycle hooks, and sandbox boundaries staying stable.

Without the chain: the natural pattern is "Claude, design the plugin SDK," generate 800 lines, find out two weeks later that `beforeChapterRender` doesn't have access to AST metadata, change the hook signature, break every example plugin.

With the chain: spec-writer produces a brief that names every hook's signature, inputs, outputs, side-effects, and tenant-isolation behavior. Validator checks the implementation against that brief. Mistakes get caught at the brief approval — the second human checkpoint — not after the API is published.

### 2. Backend/frontend split is already the bookbuilder web app's architecture

The roadmap explicitly calls out:
- Backend: Python API layer + worker queues
- Frontend: React, Next.js, TipTap or Lexical, Monaco

That's the *exact* split backend-builder and frontend-builder are scoped to. Backend-builder can't touch React; frontend-builder can't touch Python services. Two clean context windows. Zero accidental coupling.

### 3. Each publishing integration becomes a template

KDP, Apple Books, Google Play, Gumroad, Shopify, Leanpub, Lulu, Draft2Digital — eight integrations with the same shape (OAuth + metadata + upload + status). The chain turns each into a 2-day template execution instead of a 2-week design exercise. After the first integration:

```
story-writer: "As an author I want to publish to Apple Books..."
spec-writer:  (reads the KDP brief, produces Apple Books brief with the diffs)
backend-builder: implements
test-verifier: writes acceptance tests against story
validator:    confirms parity with KDP behavior
```

### 4. Story-writer forces vague roadmap items into concrete features

Today the AI Content Layer reads:
> auto summaries, glossary generation, chapter quizzes, terminology extraction, index generation via embeddings, style consistency checks, translation, reading-level adaptation, audiobook narration prep, citation formatting

That's ten features hiding in one bullet. Story-writer breaks each into:
> As a textbook author, I want auto-generated chapter summaries so that readers can preview content before purchase. Acceptance: summary is ≤ 150 words, preserves key terms from the glossary, regenerates only when chapter content changes.

Suddenly the roadmap item is shippable. Even better: story-writer surfaces *open questions* ("does 'preserves key terms' mean exact-match or semantic similarity?") so they get answered by a human, not guessed by an LLM.

### 5. The validator is the long-term insurance policy

Bookbuilder will have business-critical security-sensitive code (payment, OAuth, DRM, tenant-isolated storefront, license keys). Validator's standard pass — auth checks, tenant isolation, secrets in logs, raw errors exposed to clients — catches exactly the bugs that hurt most.

Without validator: bookbuilder gets a security incident in year 2.
With validator: every PR runs the same security pass, every time.

### 6. Hub keeps bookbuilder lean

Bookbuilder's own `.claude/agents/` only holds *bookbuilder-specific* agents — the chapter validator, the theme conformance checker, anything that encodes the Markdown-to-book domain. The generic dev workflow lives in the hub. When the hub improves (drift loop), bookbuilder gets the improvement via `agent-hub sync`. No copy-paste maintenance.

### 7. Drift loop turns surprises into compound improvements

Bookbuilder is the project most likely to surprise the hub: it's Python (not Node/TS), it's been around long enough to have legacy decisions, and the roadmap is ambitious enough to stress every agent.

That's exactly what the drift loop wants. Each surprise — "researcher missed the AST traversal in `bookbuilder/parser/`", "spec-writer didn't flag the pyproject.toml dependency conflict" — becomes a hub improvement that *every other project* inherits.

### 8. Specific quantitative wins (rough estimate, to be measured)

These are educated guesses, worth measuring against the first 3 features run through the chain:

| Effect | Estimated impact |
|---|---|
| Time saved per feature by avoiding the 1–2 "wrong abstraction" rewrites | 2–4 days |
| Bugs caught at validator that would have hit prod | 1–3 per feature |
| Onboarding time if a second person joins | Days, not weeks (the agents *are* the onboarding doc) |
| Roadmap velocity over 6 months | 30–50% more features shipped because each one is on rails |

---

## What the hub does *not* solve for bookbuilder

Honest accounting — these are bookbuilder problems the hub doesn't touch:

- **Plugin sandbox security.** That's a bookbuilder-specific architectural decision; agents can't make it.
- **Choosing AST library** (mdast vs Pandoc vs custom). A judgment call for a human + spec-writer to think through together.
- **Commerce regulations** (sales tax, GDPR, ebook DRM rules). Domain knowledge that needs human research, not agent automation.
- **Theme aesthetics.** Designers, not agents.
- **Reader engagement product strategy.** Product, not engineering.
- **The "Markdown-to-book" *quality*.** Whether the rendered PDF looks good is a domain problem belonging in bookbuilder itself.

The hub buys engineering discipline. It does not buy product judgment or domain expertise.

---

## Recommendation

Install the hub's factory chain into bookbuilder as the first canary — *before* expanding the hub to more projects. Reasoning:

1. **Bookbuilder is the most ambitious roadmap I have.** Maximum stress on every agent.
2. **It's Python, not Node.** Forces the agents to be language-agnostic from day one.
3. **Roadmap item #1 (Plugin SDK) is contract-heavy.** Perfect first feature for the chain — high stakes, well-bounded.
4. **If the chain works for bookbuilder, it works for anything.** If it doesn't, the surprises feed straight back into the hub.

Concretely: after Phase 1 of the hub plan (the 7 factory agents exist), run roadmap-1's "Plugin SDK" item through the chain. Document every surprise. Update the hub. Then run "Unified AST Pipeline" as the second canary. By the third feature, the agents have absorbed bookbuilder's idioms and the velocity gain becomes obvious.

That sequencing also delivers the [00-agent-hub-plan.md](../plan/00-agent-hub-plan.md) success criterion #1 ("installed in 2+ projects, used for 3+ real features") naturally — the canaries *are* the proof.
