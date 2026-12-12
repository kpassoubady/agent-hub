# Diagrams

Visual explanations of how the agent hub works. All diagrams use [Mermaid](https://mermaid.js.org) and render natively on GitHub — no images to maintain.

| Diagram | Shows |
|---|---|
| [01-factory-chain.md](01-factory-chain.md) | The 7-agent factory chain, three human checkpoints, and the loop-back paths |
| [02-distribution.md](02-distribution.md) | How a single hub feeds Claude Code (global install), Devin (per-workspace sync), Gemini/Antigravity (plugin), and GitHub Copilot |
| [03-drift-loop.md](03-drift-loop.md) | How real-project surprises become hub improvements that benefit every consuming project |
| [04-loop-framework.md](04-loop-framework.md) | The generic loop lifecycle: 5 phases, 3 operating modes, escalating context, and state persistence |
| [05-graph-engine.md](05-graph-engine.md) | The generic graph structure (fan-out, fan-in, reality anchor) and feature-factory's backend/frontend step redrawn as an explicit graph |
| [06-adaptive-engine.md](06-adaptive-engine.md) | The thin wrapper: planner agent declares extra pre/post gates → graph-engine runs them around one opaque `feature-factory-chain` node |
| [07-run-feedback.md](07-run-feedback.md) | A completed run's artifacts feeding mechanical checks, the scorecard shown inline at the checkpoint, and the maintainer-invoked `hub-improve` consumer that turns recurring inbox proposals into human-approved hub edits |
| [08-batch-mode.md](08-batch-mode.md) | `--batch` roadmap runs: one approval, per-feature chain and local commit, the `--limit N` segment stop with `RESUME.md`, and how it differs from a hard stop |

## Editing

Open the source `.md` file and modify the ` ```mermaid ` block. GitHub re-renders on push.

To preview locally before pushing:
- VS Code: Markdown Preview Mermaid Support extension.
- CLI: `mmdc -i diagram.md -o diagram.png` (requires [mermaid-cli](https://github.com/mermaid-js/mermaid-cli)).
