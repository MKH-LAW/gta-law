# Methodology

**English** · [Русский](ru/methodology.md)

How the method works, written for someone who is not a developer. The agent-facing
version of the same rules is [`AGENTS.md`](../AGENTS.md); when the two differ,
`AGENTS.md` is the one the agent follows.

This is a working method for organising legal paperwork. It is not legal advice,
and the examples of deadlines and procedures are things to verify against current
law, not statements of it.

## 1. The idea in one page

You have a pile of documents: decisions, complaints, replies, receipts, scans,
Word drafts, PDFs. Over time nobody can say which reply answers which complaint,
which file is the signed copy, what was actually filed, and what is due next.

The method gives an AI agent (Claude Code, Codex or similar) a fixed set of rules
for building and keeping a **vault**: a folder of plain Markdown pages and small
registries that sits next to your original files. The agent reads your documents,
writes a short *snapshot* page for each one, records how documents relate, tracks
deadlines and keeps a log. You decide what matters and what is sent. The vault is
plain text, so you can read it in any editor (Obsidian works well), search it,
back it up and put it under version control.

The method came from three years of use on Russian court, enforcement-service
(ФССП), prosecutor and administrative correspondence. It keeps Russian legal terms
and field values in Russian, because the tools match them literally.

## 2. Five ideas that make it work

1. **A document is not a file.** The legal text (a *canonical document*, ID
   `DOC-…`) is one thing. Its Word draft, its signed PDF, its scan and a copy in
   another folder are *file variants* (IDs `FILE-…`) of that one document. Whether
   a file is signed is a property of the file, not of the document.
2. **Originals are never touched.** Everything under `raw/` is evidence. The agent
   only reads it. All notes, extracted text and summaries go into `wiki/`.
3. **Evidence beats inference.** Two documents that mention the same case or
   enforcement number are not thereby an answer and a question. A relation
   (`responds_to`, `challenges`, …) is recorded only when the text supports it; a
   shared number gives only a weak *context* link.
4. **Presumed is not confirmed.** A complaint you finished writing may or may not
   have been sent. The method lets the agent create a control point at once (a
   *presumed* filing, for internal tracking) but forbids calling it "filed" until
   a receipt, portal record or registration proves it.
5. **History is kept.** Wrong entries are marked rejected or superseded and a
   corrected entry is added next to them. Decision logs are append-only. Nothing is
   tidied up by deletion.

## 3. The layers

```text
raw/sources/        your originals, read-only
        |
        v   (agent reads, extracts text with MarkItDown / OCR)
wiki/extracted-sources/    derived text + provenance (hashes, tool, completeness)
        |
        v
wiki/document-snapshots/   one page per document: kind, dates, parties, result, links
wiki/file-variant-index.md which files belong to which document, signed or not
wiki/document-relationship-index.md   directed links: complaint -> challenged act, answer -> request
wiki/procedural-chain-registry.md     processes: subject, status, next action
registry/deadlines.jsonl              control points with dates and filing status
registry/control-actions.jsonl        append-only history of decisions
        |
        v   (tools build)
derived/            a local database for search and checks; generated, never edited
```

`wiki/index.md` lists every page; `wiki/log.md` records every ingest, durable query
and lint pass. The templates are in [`templates/vault/`](../templates/vault/); a
worked fictional example is in [`examples/demo-vault/`](../examples/demo-vault/).

## 4. How the agent and the human split the work

| Step | The agent does | The human does |
|---|---|---|
| Collect | Nothing without being asked. | Put originals in `raw/sources/`; decide what belongs in the vault. |
| Read | Extract text (MarkItDown first, OCR as a fallback), note how complete it is, flag unreadable pages. | Look at scans the agent marks `needs_review`; correct what the agent cannot read. |
| Classify | Create or update the snapshot, variants, relations and chain; keep uncertain fields visible. | Confirm legal characterisation where it matters; reject a wrong link. |
| Link | Record a relation only with textual support; use a context link otherwise. | Decide whether an ambiguous candidate is real. |
| Draft | Prepare the text with the drafting skills; check it against the self-review checklist; keep service remarks out of the filing text. | Agree the theses, review and approve the final version, sign. |
| File | Prepare the package and the payload. **Never sends without explicit permission.** | Sign, submit, keep the receipt, tell the agent what happened. |
| Control | Create a control point when a document is finalised; compute the internal date; read incoming answers and propose follow-ups; run lint. | Decide whether an answer is enough; authorise calendar entries; close or reopen a point. |
| Verify | Say what was checked and how; say what was not. | Check legal conclusions and current norms. |

A useful rule of thumb: the agent keeps the books; the human holds the pen, the
signature and the decision to act.

### A typical session

1. Start the agent in the vault folder. It reads `AGENTS.md`, `wiki/index.md` and
   the pages relevant to your task.
2. You drop a new decision into `raw/sources/` and say "ingest this".
3. The agent extracts the text, writes the snapshot, binds the file to its
   document, checks whether the text names an earlier complaint or request, adds a
   relation if the text supports it, updates the chain and any control point,
   updates the index, and appends a log entry. It tells you what it was unsure about.
4. You answer the questions ("yes, that letter answers the second complaint"), and
   the agent records the decision with its source.
5. Before any new filing, the agent runs the *recent filing check* (section 6) and
   tells you whether something similar was filed lately.

## 5. What the demo shows

Open [`examples/demo-vault/`](../examples/demo-vault/). All names and numbers are
invented. It shows, in seven documents:

- **One document in two files.** The complaint exists as an editable Word file and
  a PDF with a signature mark. One `DOC`, two `FILE` rows; signature status sits on
  the files.
- **An ambiguous relation.** A bank letter mentions the same enforcement number as
  the complaint, but not the complaint. The letter is *not* recorded as an answer;
  the candidate row stays `candidate_review`, and only a context link is confirmed.
- **An incomplete OCR text.** A scanned reply was recognised only up to the middle
  of page 1. The snapshot is `draft`, `needs_review: true`, with empty fields
  instead of guesses, and a row in the semantic audit index.
- **A filing that is prepared but not confirmed.** A draft challenge has no
  receipt. Its control point is `presumed`; the chain says `prepared_not_proven_sent`.
  The agent must ask, not assume.
- **An internal reminder.** One control point is a personal reminder
  (`ручной_контроль`, `control_date_kind: internal_reminder`). It must never be
  reported as a statutory deadline.

## 6. Procedures worth knowing

### Recent filing check

Before preparing a repeat request and before any new filing, the agent looks at
what was filed in the last N days (default 10). The goal is to detect duplicates,
not to set a response deadline. A repeat needs its own reason: the legal term has
expired after competent receipt, a new act or fact appeared, the answer was
incomplete, or an independent procedural deadline applies. No answer after a day
or two is not a reason. This check never authorises filing.

### Deadline control

When an outgoing complaint, application, motion, appeal or claim is finalised, the
agent creates a control point in the same session. With the shipped default
policy nothing is assumed: the internal clock starts only from a confirmed
filing or from a filing date you give, and until then the control point asks
whether the document was filed. If you opt in to the house policy
`document_date_as_filing` (the demo vault does, as an example), the document date
stands in for the filing date, for **internal** control only and marked
`presumed`. The statutory clock starts on its own legal trigger and needs its own
evidence.
Registration and forwarding neither reset the clock nor close the control. If no
external deadline is confirmed, a fallback internal period (shipped default: 14
calendar days) is used, and the result is labelled as an internal control
reminder, not a statutory deadline. Calendar
entries are created only with your explicit permission.

### Legal text versus service notes

Text that goes into a filing contains the circumstances, the arguments, the norms
and the demands. Notes about how it was prepared (page counts, packaging,
character-limit checks, the use of AI, quote adaptations) stay in the message to
you and in working notes.

### Semantic audit

When a field is uncertain, the agent re-reads the linked files before asking you.
It leaves unresolved rows visible in an audit index. It never raises confidence
because a conversion succeeded.

## 7. Configuration

The toolkit runs on one machine. Paths come from environment variables; nothing is
hardcoded. (These names are shared with the tools, extraction and skills parts of
the toolkit.)

| Variable | Meaning | Default |
|---|---|---|
| `GTA_VAULT_ROOT` | Vault root: the folder with `wiki/`, `registry/`, `raw/`, `derived/`. | Nearest parent of the current directory that contains `wiki/index.md`, else the current directory |
| `GTA_SOURCES_ROOT` | Read-only folder with your original files. The logical path prefix `raw/sources/` resolves to it when `raw/sources` is not itself a link to it. | `$GTA_VAULT_ROOT/raw/sources` |
| `GTA_DERIVED_DIR` | Generated database, indexes and exports. | `$GTA_VAULT_ROOT/derived` |
| `GTA_RUNTIME_DIR` | Generated runtime files (source inventory, locks, caches). Not legal canon. | `$GTA_VAULT_ROOT/.gta-runtime` |

Optional behaviour variables used by the tools: `GTA_TIMEZONE` (default
`Europe/Moscow`, defines "today" for deadline control) and one override per registry
file name (for example `GTA_RELATION_INDEX`, `GTA_DEADLINES`, `GTA_DEADLINE_POLICY`;
the full list is in `tools/CONFIG.md`). An optional `registry/authority-aliases.json`
lets the tools normalise authority names; a new vault works without it.

Example:

```bash
cp -R templates/vault ~/my-vault
export GTA_VAULT_ROOT=~/my-vault
export GTA_SOURCES_ROOT=~/my-originals
```

### Vault file contract

These are the paths the tools read, relative to `GTA_VAULT_ROOT`.

| Role | Path |
|---|---|
| Snapshots | `wiki/document-snapshots/DOC-YYYY-NNNNNN.md` |
| Relationship index | `wiki/document-relationship-index.md` |
| Chain registry | `wiki/procedural-chain-registry.md` |
| File-variant index | `wiki/file-variant-index.md` |
| File lookup index (optional) | `wiki/file-lookup-index.md` |
| Extracted text | `wiki/extracted-sources/` |
| Control points | `registry/deadlines.jsonl` |
| Decision history | `registry/control-actions.jsonl` |
| Policy | `registry/deadline-policy.json` |
| Source prefix in wiki pages | `raw/sources/…` |

Identifier formats: `DOC-YYYY-NNNNNN`, `FILE-YYYY-NNNNNN`, `REL-YYYY-NNNNNN`,
`CHAIN-YYYY-NNNNNN`, `DL-YYYY-NNNNNN`. Log headings: `## [YYYY-MM-DD] ingest|query|lint | Title`.

Table formats, in short: the relationship index is a table whose rows start with
`` | `REL-… `` and have nine cells (id, type, source, target, chain or `none`,
link basis, confidence, review bucket, evidence). The chain registry is a table
with the columns Chain ID, Subject, Type, Anchor, Number, Status, Documents, Next
action (plus optional `### CHAIN-…` YAML blocks). The file-variant index matches
columns by name (Variant ID, Document ID, Signature, Format, Source path).
Snapshots have YAML-style front matter with JSON lists (`["A", "B"]`). Rows in
HTML comments are ignored by the tools, which is how the templates ship their
example rows.

## 8. Configurable policy versus universal rule

Some rules are structural and are not meant to be changed: do not touch `raw/`;
presumed is not confirmed; keep history; no external action without permission;
no relation from a shared number alone. Others are house policies that came from
one person's practice. They are labelled as such, and you can change them (ask the
agent to record the change):

| Policy | Shipped default | Where it lives |
|---|---|---|
| Filing clock for internal control | **Nothing is assumed** (`confirmed_filing_only`): the clock starts from a confirmed filing or an explicit override. The owner's original practice, `document_date_as_filing` (the document date stands in for the filing date, status `presumed`), is an opt-in setting; the demo vault switches it on and labels it an example policy | `registry/deadline-policy.json`, `clock` |
| Fallback internal period (an internal control reminder, not a statutory deadline) | 14 calendar days | `registry/deadline-policy.json`, `fallback_internal_control` |
| Recent-filing window | 10 days | `AGENTS.md`, "Recent filing check" |
| Black font in legal documents | On | Drafting skill; `AGENTS.md` |
| Word-first approval, PDF only after approval | On | Drafting skill; `AGENTS.md` |
| Per-channel submission spacing (for example the FSSP section of Gosuslugi) | See the playbooks | `docs/playbooks/` |

The production calendar (non-working days and transfers) for 2023-2027 was checked
on 2026-11-29 against the Government decrees No. 1505 of 29.08.2022, No. 1314 of
10.08.2023, No. 1335 of 04.10.2024, No. 1466 of 24.09.2025 and No. 1187 of
17.09.2026 (the 2027 decree was read on publication.pravo.gov.ru; listed in
`calendar_sources` in the policy). Norm references (for example periods under
ФЗ №229-ФЗ and №59-ФЗ) are **not verified**: the policy says so, and the skills'
legal-source check is the place to verify them. Set `verified_on`/`review_by` when
you check things again, add the next year's calendar before it starts, and
re-check before relying on any date in a real filing.

## 9. Limits

- The method organises and tracks; it does not decide your legal position.
- Agents misread scans and mislabel documents. The method makes uncertainty
  visible (`needs_review`, audit index); it does not remove it.
- Dates computed by the tools are internal controls. A real statutory deadline
  needs its own trigger and evidence.
- The calendar logic covers the years listed in the policy (2023-2027). For any
  other year the tools do not guess: working-day and next-working-day arithmetic
  raises `CalendarYearError`, and an assessment shows the issue "Календарь …
  не проверен" with no computed date. Plain calendar-day periods do not depend on
  the production calendar. Add the next year (`CALENDAR_TRANSFERS` in
  `tools/court_deadline_rules.py`, `calendar_sources` and `calendar_years` in the
  policy) as soon as the Government decree is published; the 2028 decree is
  normally issued in the autumn of 2027.
- The vault contains personal data. Keep it private and out of public
  repositories; this repository holds only the method, tools, templates and a
  fictional demo.

## 10. Glossary

| Term | Meaning |
|---|---|
| Vault | The folder of Markdown pages and registries the agent maintains. |
| Snapshot | One page per canonical document. |
| Canonical document (`DOC`) | The legal text or act, independent of its files. |
| File variant (`FILE`) | A physical file of a document: Word, PDF, scan, signed or unsigned copy. |
| Relation (`REL`) | One directed assertion between two things, with type, evidence and review status. |
| Chain (`CHAIN`) | A process with a subject: for example a complaint and its answers. |
| Control point (`DL`) | A tracked date: a deadline, a check or an internal reminder. |
| `presumed` / `confirmed` | Filing assumed for internal tracking / proven by a receipt or record. |
| `жалоба`, `ходатайство`, `заявление`, `запрос`, `иск` | Complaint, motion, application, request, claim. |
| `постановление`, `определение` | Decision (of an official), ruling (of a court). |
| `ИП` | Enforcement proceeding (исполнительное производство). |
| ФССП | Federal Bailiff Service. |
| `частное лицо` | "Private person": the authority value for documents written by an individual. |
