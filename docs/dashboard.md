# Dashboard

A local web page for the daily work on a vault: what needs attention, which
filed documents are waiting for an answer and until when, how documents and
chains relate, and whether the files on disk match the file registry.

It reads the vault, shows it, and lets you **record a decision** about a
control action. It never files a complaint, never contacts a court or an
authority, never sends mail, and never edits a card, a registry or an
original. The only canonical file it can write is the append-only journal
`registry/control-actions.jsonl`, and only after an explicit confirmation
(see [Confirming a decision](#confirming-a-decision)).

> Dates shown here are a working aid, not legal advice. Check every date that
> matters against the source document and the current text of the law.

## What it shows

The page of the built-in `tools/run_court_dashboard.py` (queues, chains,
documents) with a workspace layer on top. Language of the interface: Russian.

| Section | Content |
|---|---|
| Поданные документы и сроки | Filed documents, filing date, control date, recorded answer, and the reasons a date still needs a check. Overdue control, due in 7 days, possible answers. |
| Рабочая очередь | Control actions in six categories: overdue control, specific action, candidate answer to verify, awaiting response, data needed, completed. |
| Дела и цепочки | Procedural chains with a timeline of their documents and actions. |
| Карточки документов | All document cards, paged; open the card or the original in the browser. |
| Оригиналы | Catalogue of the original files found on disk (needs the audit, below). |
| Поиск доказательств | Optional, see [Evidence search](#evidence-search-optional). Hidden when not configured. |
| Полнота базы | Audit of files on disk against the file registry (needs the audit). |
| Связи и ответы | Documents without a direct response or reaction in the relationship index. A missing link is not proof that no answer exists. |
| Решения на подтверждение | Saved proposals waiting for confirmation or cancellation. |

Counts are for the whole registry; paging applies to the current selection.
"No recorded answer" never means "no answer" and "control date passed" never
means "a deadline was missed in law".

## Start it

Python 3.11 or newer, standard library only. After `scripts/install.sh` the command works from any directory inside the environment it created (`.venv`); without installing, run it from the repository root:

```bash
export GTA_VAULT_ROOT=/path/to/your/vault      # or: cd into the vault, or --root
python3 -m dashboard
```

The command prints the address (default `http://127.0.0.1:8765/`; if the port
is busy a free one is chosen). With the demo vault, work on a copy so that
nothing in the repository changes:

```bash
cp -R examples/demo-vault /tmp/demo-vault
python3 -m dashboard --root /tmp/demo-vault
```

At start the dashboard builds the graph (`derived/court-graph/sqlite/…`) if it
is missing or older than the vault. The button ↻ in the page rebuilds it again
when you have edited the vault. `--refresh-interval 60` does the same in the
background every 60 seconds. The graph is disposable.

The file audit and the catalogue of originals are built on demand, because
hashing a large archive takes time:

```bash
python3 -m dashboard --audit        # prints a summary and exits
```

Options: `--root`, `--host`, `--port`, `--no-confirm` (read-only mode),
`--refresh-interval`, `--audit`, `--allow-non-loopback`.

### Configuration

Paths come from the same `GTA_*` variables as the tools; see
[`tools/CONFIG.md`](../tools/CONFIG.md). Used here: `GTA_VAULT_ROOT`,
`GTA_SOURCES_ROOT` (where originals are opened from and scanned),
`GTA_RUNTIME_DIR`, `GTA_DERIVED_DIR`, the registry overrides,
`GTA_TIMEZONE`, `GTA_OBSIDIAN_VAULT_NAME`, `GTA_DASHBOARD_HOST` and
`GTA_DASHBOARD_PORT`. One variable belongs to the dashboard alone:
`GTA_EVIDENCE_SEARCH_COMMAND` (below).

State of the dashboard lives in `$GTA_RUNTIME_DIR/dashboard/`
(default `<vault>/.gta-runtime/dashboard/`): `outbox/` (proposals),
`journal-backups/`, `completeness-audit.json`,
`original-source-inventory.json`, `sync-status.json`, `canonical.lock`. It is
not legal canon and is safe to delete; deleting `outbox/` discards unconfirmed
proposals.

## Confirming a decision

Recording a decision takes two separate steps, so that a misclick cannot
change the journal.

1. **Propose.** Open an action, choose what you decided (record a received
   answer, reject a candidate, propose completion, propose reopening) and, where
   the decision rests on a document, choose that supporting document. The
   proposal is checked against the graph and saved as a file in
   `outbox/`. The journal is **not** touched. The page says so.
2. **Confirm.** In «Решения на подтверждение» review the proposal and press
   «Подтвердить запись в журнал» (the browser asks once more). Only then:
   * the vault must be unchanged since the page was loaded (a digest of every
     snapshot and registry is compared; otherwise nothing is written and you
     are asked to reload and re-check);
   * the graph is rebuilt and the event validated against it;
   * the previous journal is copied to `journal-backups/<proposal-id>.jsonl`;
   * one line is **appended** to `registry/control-actions.jsonl`, marked
     with the proposal id. Confirming the same proposal twice writes nothing
     the second time;
   * the graph is rebuilt again so the page shows the new state.

A proposal can be cancelled at any time before it is confirmed. A completed
decision is reversed by a new «reopened» decision; the journal is never
rewritten. With `--no-confirm` the page can save proposals but the server
refuses every confirmation.

## What it never does

* No filing, no sending, no calls to any court, portal or mail server. The
  dashboard itself makes no outgoing network connection (an evidence-search
  adapter you configure is your own program and does what you wrote).
* No edits to cards, registries, the deadline policy or originals. The one
  append to the journal is described above.
* No login and no secrets. It therefore binds to `127.0.0.1` only and refuses
  another host unless `--allow-non-loopback` is given; do that only behind your
  own access control. Requests are accepted only with the server's own `Host`
  name; writes also need a per-run CSRF token and a local `Origin`. Responses
  carry a restrictive content-security policy.
* Logs hold the method and path only, never a query or a document id.
* It does not decide anything in law: the control dates come from
  `registry/deadline-policy.json` and the rules in `tools/`, and the page
  keeps saying which dates are estimates or need a check.

## Originals and the file audit

Originals open in the browser from the registered path of the card: a PDF
inline, other formats as a download, always with the SHA-256 in the
`X-Source-SHA256` header. Only files that resolve inside the vault or `GTA_SOURCES_ROOT` can be
opened: a card opens the path registered for it, the catalogue opens files of
the audit inventory by an opaque key. Paths never appear in URLs.

`--audit` compares three things and writes the result under the state folder:

* files found under the sources root (PDF, DOC, DOCX, ODT, TXT, XLS, XLSX), hashed;
* the file registries (the file-variant index and the file-lookup index);
* the graph.

It reports files **without a registry entry**, registered files **missing on
disk**, and files whose **content differs** from the SHA recorded at
registration. A clean audit means the files match the registry, not that the
legal record is complete.

## Evidence search (optional)

Off unless `GTA_EVIDENCE_SEARCH_COMMAND` names an adapter command. The
dashboard has no search engine of its own; the adapter is how you connect one
(a text index, a memory service, anything read-only). Each query runs the
command without a shell (90 s limit), sends `{"query": "..."}` on stdin and
expects one JSON object on stdout:

```json
{
  "status": "ok",
  "retrieval_mode": "semantic",
  "retrieval_errors": [],
  "evidence": [
    {
      "logical_document_id": "DOC-2026-000001",
      "source_kind": "extracted_source",
      "source_path": "wiki/extracted-sources/0001-enforcement-order-pdf.md",
      "sha256": "…",
      "warnings": [],
      "passages": [{"line": 3, "quote": "…"}]
    }
  ]
}
```

Use `"status": "needs_review"` when the result is partial. The output is
reduced to these fields and lengths before the page sees it. A search hit is a
pointer to a passage, not proof: the page tells the reader to check the
original. If the command fails, the rest of the dashboard keeps working.

## Tests

```bash
python3 -m pytest tests/dashboard -q
python3 -m ruff check dashboard tests/dashboard
```

The tests copy `examples/demo-vault` to a temporary directory, start the
server on a free port and check the counts of the demo vault, the proposal and
confirmation flow (including that the shipped demo is not modified), the
audit, the optional search and the security checks.
