# Commit approval edits after a re-stop too (PR 21, F13)

`feature-factory` "During the build": the commit of decision-log and planning edits covers only the first approval. An answer to a re-stopped story adds an uncommitted `llm-context/decisions.md` entry, which the final `check` counts as a scope change.

Owed: reword to "after each approval, including a re-stop's, before that story builds".
