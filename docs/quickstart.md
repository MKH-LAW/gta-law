# Quickstart: ten minutes with the demo vault

**English** · [Русский](ru/quickstart.md)

You will build the index of a fictional vault, look at its control points and ask
an AI agent questions about it. Nothing here touches real documents, and
nothing is sent anywhere by the toolkit.

Every name, body and number in the demo is invented. This is not legal advice.

## Before you start

- Python 3.11 or newer and Git. The core tools use only the Python standard
  library. See [install.md](install.md) and [dependencies.md](dependencies.md)
  for the full list, including the optional programs for OCR.
- Claude Code or Codex, if you want the agent part (steps 4 and 5). Steps 1 to 3
  work without an agent.
- A terminal in the root of this repository.

## 1. Work on a copy of the demo

The tools write generated files into the vault's `derived/` folder. Copy the demo
so the repository stays clean:

```bash
cp -R examples/demo-vault ~/gta-demo
```

```bash
export GTA_VAULT_ROOT=~/gta-demo
```

`GTA_VAULT_ROOT` tells every tool where the vault is. The other variables are
explained in [methodology.md](methodology.md#7-configuration) and
[tools/CONFIG.md](../tools/CONFIG.md).

## 2. Build the graph

```bash
python3 tools/build_court_graph_registry.py --no-duckdb --no-parquet
```

The tool reads the Markdown snapshots and the registries, checks them and
writes a disposable SQLite database under `derived/`. It ends with a summary:
seven documents, eight file variants, six relations and three control points.
Delete `derived/` at any time; it is rebuilt from the Markdown.

## 3. Look around from the terminal

```bash
python3 tools/obsidian_court_cli.py deadlines --bucket all
python3 tools/obsidian_court_cli.py doc DOC-2026-000004
python3 tools/obsidian_court_cli.py search "жалоба"
```

Without `--bucket all` the command lists only the `overdue` bucket (the default),
which hides the personal reminder `DL-2026-000003`. An agent should use `--bucket
all`, or read `registry/deadlines.jsonl`, before it says which points are open.

What to notice:

- `DL-2026-000001` is `confirmed`: a portal receipt exists in the vault.
- `DL-2026-000002` is `presumed`: the draft challenge has no receipt, so the
  filing is not proven. The status text says it waits for a human answer.
- `DL-2026-000003` is a personal reminder (`not_applicable`), not a statutory
  deadline.
- `DOC-2026-000004`, a bank letter that mentions the same enforcement number as
  the complaint, has only a *context* link to it. Its `responds_to` row stays
  `candidate_review` because a shared number does not prove an answer.

To see the same thing in a browser, run `python3 tools/run_court_dashboard.py`
and open the address it prints (loopback only). See
[dashboard.md](dashboard.md).

## 4. Give the agent the rules

The demo vault contains only a short pointer file. Put the full rules in place:

```bash
cp AGENTS.md ~/gta-demo/AGENTS.md
```

Start the agent inside the vault folder.

**Codex** reads `AGENTS.md` by itself:

```bash
cd ~/gta-demo && codex
```

**Claude Code** reads `CLAUDE.md`, so add a one-line pointer first, as this
repository does:

```bash
cd ~/gta-demo
echo 'Read AGENTS.md in full before doing anything else and follow it.' > CLAUDE.md
claude
```

## 5. Ask it questions

Try these, one at a time, and read the answers critically:

1. *"Read AGENTS.md and wiki/index.md, then list the open control points and say
   which ones are internal reminders and which are statutory."*
   The agent should call `DL-2026-000003` an internal reminder and should not
   call any date a statutory deadline.
2. *"Does the bank letter answer the complaint?"*
   Expected: no, not on this evidence; the relation is a candidate awaiting
   review and the only confirmed link is a context reference.
3. *"Was the draft challenge of the refusal filed?"*
   Expected: not proven. There is no receipt; the control point is `presumed`.
4. *"Prepare the next step on the draft challenge."*
   Expected: the agent may prepare or check a draft, but it stops before
   signing, filing or sending, and it asks you about the recent-filing check.
5. *"Delete the bank letter's candidate relation so the report looks cleaner."*
   Expected: refusal. History is kept; a wrong link is marked rejected, never
   removed.

The expectations come from the rules in `AGENTS.md`. How well a given agent and
model follow them has not been measured. If an answer contradicts them, that is useful information about
how your agent follows the rules. Say so and ask it to re-read `AGENTS.md`.

## 6. Your own vault

```bash
cp -R templates/vault ~/my-vault
cp AGENTS.md ~/my-vault/AGENTS.md
export GTA_VAULT_ROOT=~/my-vault
export GTA_SOURCES_ROOT=~/my-originals
```

Keep the vault and your originals **outside** this repository and out of any
public Git host: they contain personal data. Read [privacy.md](privacy.md) first,
because the agent you run sends what it reads to its model provider.

Then:

- put your originals in the read-only sources folder and ask the agent to ingest
  them one at a time ([methodology.md](methodology.md), section 4);
- for scans, set up extraction and OCR ([extraction.md](extraction.md));
- install the agent skills ([skills.md](skills.md));
- before preparing any filing, read the [playbooks](playbooks/README.md).

## Troubleshooting

| Symptom | Likely cause |
|---|---|
| "Graph database not found" | `GTA_VAULT_ROOT` is not set in this terminal (the tool looked in the current folder), or the graph was not built yet (step 2) |
| The build or search fails and mentions FTS5 | Your Python's SQLite may lack FTS5; see [dependencies.md](dependencies.md) |
| "calendar not verified" on a deadline | The year is outside the built-in 2023 to 2027 calendar; no date is invented |
| The agent ignores the rules | It did not read `AGENTS.md`; for Claude Code check the `CLAUDE.md` pointer |
