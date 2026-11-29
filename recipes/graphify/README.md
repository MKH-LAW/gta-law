# Graphify recipe: explore material and code as a graph

Optional. [Graphify](https://github.com/Graphify-Labs/graphify) turns a folder
of code, notes, PDFs and images into a navigable knowledge graph
(`graph.html`, `graph.json`, `GRAPH_REPORT.md`). Use it to **explore**: "what
does this toolkit's code connect to?", "which wiki pages cluster together?".

## What a Graphify graph is not

- **Not procedural relations.** An edge in Graphify (`EXTRACTED`, `INFERRED`
  or `AMBIGUOUS`) is a similarity or reference found by a parser or a model. It
  is not a `responds_to`, `challenges` or `cancels` assertion. Those live only in
  `wiki/document-relationship-index.md` and need evidence (`AGENTS.md`, "Local
  graph registry"). Never copy a Graphify edge into a registry.
- **Not evidence, not a deadline source, not a chain.** It never replaces the
  snapshot, the chain registry or `registry/deadlines.jsonl`.
- **Not stable.** INFERRED edges change between runs and versions.

## What leaves the machine

| Input | How it is read | Leaves the machine? |
|---|---|---|
| Code (`.py`, `.ts`, ...) | tree-sitter parse, local | No |
| Markdown, text, PDF, images | extracted by sub-agents of the assistant you run it in (for example Claude Code) | **Yes**: the content goes to that assistant's model provider |

So: running it on this toolkit's `tools/` and `extraction/` code is local. Running
it on a vault's `wiki/` sends that text to your assistant's provider, which is
the same decision as pasting it into a chat. Do that only for fictional or
de-identified material, or with a provider you are authorised to use for case
data. Graphify's own security notes say it makes no network call during
analysis other than the explicit `add <url>` fetch.

## How to run it safely

1. Install (the PyPI package is `graphifyy`, double y; Python 3.11.5 to 3.14):
   ```bash
   uv tool install graphifyy
   graphify install
   ```
   Version 0.9.123 and the Apache-2.0 licence were current in November 2026.
   Not installed or run in the session that wrote this recipe.
2. Never point it at `raw/` or at the sources folder, and never at a whole
   vault. Work on a scratch copy of what you choose, outside the vault, so its
   `graphify-out/` directory cannot land inside `raw/` or the wiki:
   ```bash
   export GTA_VAULT_ROOT=/path/to/vault
   recipes/graphify/prepare-scratch.sh /path/to/scratch   # copies wiki/*.md only
   cd /path/to/scratch && /graphify .                      # inside your assistant
   ```
3. Keep it light on a shared machine: `export GRAPHIFY_MAX_WORKERS=2`. For
   code-only refreshes `graphify update .` needs no model call.
4. Treat `graphify-out/` as disposable. Keep it out of Git: add
   `graphify-out/` to the `.gitignore` of any repository or vault you run it in.

## Licence

Apache-2.0 (the repository moved to the `Graphify-Labs` organisation; an older
listing under another owner named MIT, so check the licence of the exact
version you install). Not a dependency of this toolkit.
