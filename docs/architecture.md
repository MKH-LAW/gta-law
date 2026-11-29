# Architecture

**English** · [Русский](ru/architecture.md)

How the parts fit together and where data goes. For the method itself, read
[methodology.md](methodology.md); for the rules the agent follows,
[AGENTS.md](../AGENTS.md).

## The short version

The toolkit has one canonical store and several helpers around it.

- The **vault** is the canonical store: Markdown pages and two append-only
  JSONL journals, next to a read-only folder of originals.
- An **agent** (Claude Code, Codex) edits the wiki part of the vault under the
  rules in `AGENTS.md`, using the **skills** for drafting and review.
- **Tools** read the vault and build a disposable database for search, checks
  and a local dashboard.
- **Extraction** turns originals into text and says how good the text is.
- The **human** holds the pen: approves, signs and files.

Everything else (the SQLite and DuckDB files, the full-text index, the OCR queue,
the optional Hindsight projection) is a generated copy. Delete it and it can be
rebuilt, except the queue's working area, which is also private and
regenerable from the originals.

## Components and data flow

```mermaid
flowchart TD
    subgraph Human["Human (decides, signs, files)"]
        H1[Puts originals in raw/sources]
        H2[Approves theses and the final Word file]
        H3[Signs and files on the portal]
    end

    SRC[(raw/sources<br/>read-only originals)]
    EXT[extraction/<br/>MarkItDown, pdftotext,<br/>Tesseract OCR, queue]
    AG[Agent<br/>Claude Code or Codex<br/>rules: AGENTS.md]
    SK[skills/<br/>drafting, self-review,<br/>portal helpers]

    subgraph Vault["Vault (canonical)"]
        W[wiki/<br/>snapshots, registries,<br/>extracted text, index, log]
        R[registry/<br/>deadlines.jsonl<br/>control-actions.jsonl<br/>deadline-policy.json]
    end

    TL[tools/<br/>graph builder, deadline rules,<br/>CLI, local dashboard]
    DER[(derived/<br/>SQLite, optional DuckDB<br/>disposable)]
    PB[docs/playbooks and<br/>templates/documents]
    OUT[Drafts: theses,<br/>Word, PDF]

    H1 --> SRC
    SRC -->|read only| EXT
    EXT -->|text and provenance| W
    SRC -->|read only| AG
    AG -->|writes| W
    AG -->|appends| R
    SK --> AG
    PB --> SK
    W --> TL
    R --> TL
    TL --> DER
    DER -->|CLI and dashboard| AG
    DER -->|CLI and dashboard| H2
    TL -->|appends decisions via dashboard| R
    AG --> OUT
    OUT --> H2
    H2 --> H3
    H3 -->|receipt, status, answer| H1
```

Read the diagram as a loop: a document arrives, it is ingested, it is analysed,
a draft is prepared and approved, you file it, the receipt and the answer come
back as new originals.

## Components

### The vault

A folder with a fixed contract, described in
[methodology.md, section 7](methodology.md#7-configuration). The parts that
matter:

| Path | Role | Who writes it |
|---|---|---|
| `raw/sources/` | Your original files; the evidence | You; nobody else |
| `wiki/document-snapshots/` | One card per canonical document | Agent |
| `wiki/*-index.md`, `wiki/*-registry.md` | Variants, relations, chains, people and authorities | Agent |
| `wiki/extracted-sources/` | Extracted text and its provenance | Extraction, agent |
| `wiki/index.md`, `wiki/log.md` | Content index; append-only log | Agent |
| `registry/deadlines.jsonl` | Control points | Agent (the graph builder also generates `DL-AUTO-…` controls in the database for outgoing documents that have none) |
| `registry/control-actions.jsonl` | Append-only history of decisions on control points | Dashboard and agent, append only |
| `derived/` | Generated database and exports | Tools only |

### The agent and its rules

`AGENTS.md` is the operating schema. It states the absolute rules (never touch
`raw/`, evidence beats inference, presumed is not confirmed, no external
action without explicit authorisation, keep history, do not invent, store no
credentials) and the workflows (ingest, canonical registry, snapshots,
semantic audit, recent filing check, deadline control, graph registry, lint).
The agent is a replaceable component: any coding agent that reads `AGENTS.md`
can play the role.

### Skills

Five skills in `skills/` carry the drafting and review procedures
([skills.md](skills.md)). They run inside the agent. None of them files, signs
or sends anything by itself. Personal preferences live in a private profile
file, not in the skills.

### Tools

Standard-library Python programs in `tools/` ([tools.md](tools.md),
[dashboard.md](dashboard.md)):

- `build_court_graph_registry.py` compiles snapshots, relations, chains,
  variants, control points and the action journal into one SQLite graph and
  refuses to continue on contradictions such as a relation ID defined twice.
- `court_deadline_rules.py` classifies each outgoing document and computes
  control dates. It fails closed: a missing rule, date or evidence is reported,
  not guessed. The built-in federal calendar covers 2023 to 2027.
- `court_control_actions.py` keeps the append-only decision journal.
- `obsidian_court_cli.py` and `run_court_dashboard.py` show the result in a
  terminal and in a browser on loopback.
- `build_local_court_index.py` builds the full-text index of the snapshots.

### Extraction and OCR

`extraction/` ([extraction.md](extraction.md)) inventories originals, converts
them with MarkItDown, Poppler or LibreOffice, runs Tesseract on pages without a
text layer, and labels every result with one status. Only `ok` counts as a
successful read. Weak OCR pages become `needs_review`; nothing is invented. The
queue, OCR cache and recovery lists live in a private working area outside the
repository.

### Playbooks and templates

[Playbooks](playbooks/README.md) describe the human and agent steps from an
incoming document to a monitored filing, with a status ladder and the approval
gates. [Templates](../templates/documents/README.md) are Russian document
skeletons with English headers.

### Optional services (off by default)

Described in [optional-services.md](optional-services.md) and
[extraction.md](extraction.md): a Hindsight retrieval server and a hosted
document classifier. They are non-canonical, need an explicit flag and send
text out of the machine.

## Canonical versus derived

| Canonical (edit and review) | Derived (delete and rebuild) |
|---|---|
| `raw/` originals | `derived/` databases, Parquet, manifests |
| `wiki/` pages | Full-text index |
| `registry/deadlines.jsonl`, `registry/control-actions.jsonl`, `registry/deadline-policy.json` | Extraction queue and OCR cache (regenerable from originals) |
| `AGENTS.md` | Any Hindsight projection |

Dashboards and CLI queues are triage aids. Before you state that a deadline was
missed, that no answer arrived or that something was not appealed, open the card
and the evidence.

## Trust boundaries

1. **Originals are read-only.** The tools refuse paths outside the sources root,
   absolute paths, `..`, symlinks, files over 100 MB and files that change while
   being read. The agent is told never to write under `raw/`; this is a rule,
   not an operating-system lock, so keep a backup and consider mounting the
   originals read-only.
2. **The toolkit makes no network calls by default.** Optional services need an
   explicit flag.
3. **The agent is outside the toolkit.** The model provider behind it sees what
   the agent reads. See [privacy.md](privacy.md).
4. **The dashboard has no authentication** and can append to the decision
   journal. It binds to loopback; keep it there.
5. **Human acts stay human.** Signing, filing and sending are not automated and
   are not delegated by default.

## What is deliberately not here

No server, database engine, vector search, MCP server or daemon is installed by
default. Plain Markdown, JSONL and Obsidian links are the baseline. Anything
added on top must be proposed to the human first (`AGENTS.md`, "Tooling").
