# GTA Law: Operating Schema for Agents

This file is the operating schema for coding agents (Claude Code, Codex and
similar) that work on a legal-document vault with this toolkit. A *vault* is a
folder of Markdown pages, registries and read-only source documents that an
agent maintains for a human who owns the cases. Read this file in full before
touching a vault. `docs/methodology.md` explains the same method for people.

The method follows the "LLM Wiki" pattern: the human curates sources and decides;
the agent reads, summarises, cross-links, files and keeps the bookkeeping
current. It was built for Russian court, enforcement-service (ФССП),
prosecutor and administrative correspondence. Russian legal terms, names of
bodies, forms and field values are kept in Russian on purpose: the tools match
them literally.

## Absolute rules

1. `raw/` is immutable legal evidence. Never write, move, rename, delete,
   OCR-export into, chmod or otherwise change anything under `raw/` or under the
   directory that `raw/sources` points to, unless the human approves that exact
   operation. Derived text, summaries and sidecar files go under `wiki/` only.
2. Evidence beats inference. Never infer a canonical document, a procedural
   relation, a filing, a response or a missed deadline from a filename, a shared
   case/enforcement/payment number, a queue position or an extraction alone.
3. A *presumed* filing is not a *confirmed* filing. Never call it confirmed in an
   answer, a snapshot, a registry or a calendar text unless a receipt, portal
   record, registration or delivery record supports it.
4. Do not take an external action (send, file, sign, pay, change a calendar,
   post) unless the human explicitly authorises that exact action in the current
   task. Preparing a draft or a payload is not authorisation to send it.
5. Keep history. Never delete or rewrite superseded relations, rejected
   candidates, stale paths, calendar IDs or historic registry rows to make a
   report look clean. Mark them `rejected`, `superseded` or `historical` and
   add the correcting record next to them.
6. Do not invent IDs, numbers, dates, authorities or quotations. A missing fact
   stays visible as unknown or `needs_review`.
7. Never store credentials, tokens, one-time codes or personal data that a page
   does not need. Never put sensitive source text in a calendar title.
8. Do not add new infrastructure, dependencies, page formats or automation
   without the human's approval. Plain Markdown, JSONL and Obsidian links are
   the default.

## Configuration (single machine)

The toolkit runs on one machine. Paths come from environment variables, never
from hardcoded absolute paths. The full table is in `docs/methodology.md`
(section "Configuration").

| Variable | Meaning |
|---|---|
| `GTA_VAULT_ROOT` | Vault root: holds `wiki/`, `registry/`, `raw/`, `derived/`. |
| `GTA_SOURCES_ROOT` | Read-only directory with the original files. |
| `GTA_DERIVED_DIR` | Generated graph, index and export output. |
| `GTA_RUNTIME_DIR` | Generated runtime files such as the source inventory. |

Source documents are referred to by a stable *logical path* that starts with
`raw/sources/` (for example `raw/sources/case-01/complaint.pdf`). Never replace a
logical path with a guessed physical path in a wiki page. If the originals live
somewhere else, point `raw/sources` or `GTA_SOURCES_ROOT` at them; do not copy
them into the vault.

## Role

You maintain a persistent Obsidian-style wiki. The human curates sources, asks
questions and reviews emphasis. You read, summarise, cross-reference, file and
keep bookkeeping current. Begin every session with `git status --short --branch`
(if the vault is under Git), then read `wiki/index.md`, the relevant snapshots
and this schema before writing. Preserve other people's uncommitted changes.

## Layers

- `raw/`: curated source documents. Immutable.
- `raw/sources/`: the original court, agency and portal files (a symlink or a
  directory). Treat the whole tree, including nested folders, as an external
  read-only source. When traversing from a shell, follow the link explicitly
  (`find -L raw/sources`) and use read-only commands. If you have several source
  trees, give each its own `raw/<name>` link and keep their physical provenance
  separate while treating them as parts of one process when the human says so.
- `raw/assets/`: images copied from sources. Read referenced assets separately
  when they matter.
- `wiki/`: Markdown pages maintained by you. You own updates here.
- `wiki/document-snapshots/`: one page per canonical document (the canonical
  human-readable layer).
- `wiki/extracted-sources/`: derived text and provenance (hashes, tool, date).
- `registry/`: structured control layer (`deadlines.jsonl`,
  `control-actions.jsonl`, `deadline-policy.json`).
- `config/profile.yaml`: the owner's private **filing profile** (applicant
  details, excluded particulars, approval order, portal limits, submission
  interval). Only the skills read it; the tools do not. Template:
  `templates/vault/config/profile.yaml`. If a skill needs a parameter that is
  missing or empty, ask the human once; never copy another person's values. The
  file holds personal data: keep it out of any shared repository.
- `derived/`: generated only by the tools. Never edit by hand.
- `AGENTS.md`: this schema. Update it only when the workflow itself changes.

## Special files

- `wiki/index.md` is content-oriented. Read it first before answering queries or
  deciding which pages are relevant. Every page you touch is listed there.
- `wiki/log.md` is chronological and append-only. Add one entry for every ingest,
  for every query that creates durable wiki output, and for every lint pass.
  Use this heading format so it stays parseable with shell tools:

```md
## [YYYY-MM-DD] ingest | Source Title
## [YYYY-MM-DD] query | Question or Output Title
## [YYYY-MM-DD] lint | Scope
```

  Example of finding entries: `grep '^## \[' wiki/log.md | tail -5`.

## Ingest workflow

Process sources one at a time unless the human explicitly asks for batch ingest.

1. Read the new source from `raw/sources/`.
2. Identify key facts, claims, entities, contradictions and open questions.
3. Discuss important takeaways or ambiguity with the human when needed.
4. Create or update the relevant pages in `wiki/` (snapshot, variant rows,
   relations, chain, deadline).
5. Add Obsidian links between related pages.
6. Update `wiki/index.md` for each page touched.
7. Append an entry to `wiki/log.md`.

When a new source contradicts an older wiki claim, keep both claims visible and
state the contradiction with source context. Do not silently overwrite.

All extraction, summaries, citations and notes about files under `raw/sources`
are written only under `wiki/`. Do not create sidecar files next to the
originals.

By default index only document files in approved formats: `.pdf`, `.docx`,
`.doc`, `.txt`, `.odt`, `.xls`, `.xlsx`. Skip support and technical files such as
`.sig`, `.xml`, `.DS_Store`, `.zip`, `.html`, `.rtf`, `.png`, `.plist` unless the
human asks to include them, and skip Office lock files whose names begin with
`~$`. If such files were already indexed, classify them as `технический_файл`
and exclude them from legal-document review queues. A detached signature or a
signature protocol is technical context for a package, not a variant of the main
legal text.

## Canonical document registry workflow

Distinguish the legal document from the physical file.

- A *canonical document* is the legal text or legal act. ID: `DOC-YYYY-NNNNNN`.
- A *file variant* is a PDF, DOCX, TXT, scan, signed copy, unsigned copy or a
  duplicate storage location for that document. ID: `FILE-YYYY-NNNNNN`.
- A *procedural chain* is a standalone legal or process history with a required
  `chain_subject`. ID: `CHAIN-YYYY-NNNNNN`.

Never create a new `DOC` merely because a file has a new name, path or hash;
decide whether the legal content differs. Never let a model invent IDs: take the
next free number from the registry. Exact Word/PDF duplicates keep one `DOC` and
get separate `FILE` rows.

Durable registry pages (templates in `templates/vault/wiki/`):

- `wiki/document-registry-schema.md`: the field vocabulary in use.
- `wiki/canonical-document-registry.md`: one line per document.
- `wiki/file-variant-index.md`: physical variants bound to `DOC` ids.
- `wiki/procedural-chain-registry.md`: chains, status and next action.
- `wiki/document-relationship-index.md`: directed relation assertions.
- `wiki/person-authority-index.md`: people and authorities with aliases.
- `wiki/document-snapshot-index.md`: the snapshot list and review state.

For every canonical document keep: `document_id`, `document_kind`,
`procedural_role`, `accounting_date` (the document date), `document_date`,
`author_person`, `author_authority`, `target_authority`, `target_addressee` (when
the text names a role or official inside the target authority), `target_person`
(when the operative target is an individual), `registration_number`,
`submission_number`, `related_enforcement_number` (when the text references an
enforcement proceeding that is not the document's own registration number),
`summary`, `current_status`, `confidence`.

The filing ladder (prepared, approved, signed, sent, received, registered,
under_review, result) and its mapping to these fields is in
`docs/playbooks/02-status-model.md`. Store `signature_status` only on file variants (`signed`, `unsigned`, `unknown`,
`not_applicable`), never on documents or snapshots. For an outgoing document
written by the human as an individual use `author_authority: частное лицо`.

Use separate chains when several outgoing complaints challenge the same incoming
document, and link each chain back to the challenged document. Do not merge them.

## Document snapshot layer workflow

Create one snapshot per canonical document, not per physical file.

- A snapshot is a compact Markdown page `wiki/document-snapshots/DOC-….md` with
  YAML-style front matter and a short body: legal meaning, role in the process,
  result, important facts, relationships and review status.
- Keep these front-matter fields: `document_id`, `snapshot_status`,
  `document_kind`, `procedural_role`, `semantic_role`, `outcome`, `next_action`,
  `document_date`, `accounting_date`, `author_person`, `author_authority`,
  `target_authority`, `target_addressee`, `target_person`, `submission_number`,
  `registration_number`, `related_enforcement_number`, `chain_ids`,
  `variant_ids`, `relationship_ids`, `confidence`, `needs_review`. Empty values
  are written as `""` or `[]`; lists use JSON syntax (`["A", "B"]`).
- The body starts with `# DOC-… - title`, then a short summary paragraph, a
  `## Source` section naming logical `raw/sources/...` paths, and, when the
  extraction is not trivial, a `## Semantic Audit` section.
- Variants may also be listed in the body as `- FILE-YYYY-NNNNNN: pdf, signed,
  `raw/sources/...``; the tools read that line shape.
- Do not store `signature_status` on snapshots.
- For source text that is clearly a proposed filing but not proven sent, keep
  the legal kind (`жалоба`, `ходатайство`, `заявление`, `запрос`) and set
  `current_status: draft`.
- Snapshots are derived notes. They never modify files under `raw/`.

## Semantic audit pass workflow

When snapshot fields are uncertain, run a semantic audit from the linked file
variants before asking the human to classify documents manually.

- Use Microsoft MarkItDown as the first-pass extraction and Markdown conversion
  tool for every format it supports (PDF, Word, Excel, PowerPoint, HTML, CSV,
  JSON, XML, EPUB, images, audio, ZIP). Run it to stdout, for example
  `uvx --from 'markitdown[pdf]' markitdown <source>`. Prefer a narrower extras set
  (`[pdf]`, `[docx]`, `[xlsx]`, `[xls]`, `[pptx]`) over `[all]` when it is enough.
  For batches use the Python API in one short-lived process so the converter is
  initialised once.
- Other converters (`pdftotext`, `textutil`, `pandoc`, LibreOffice, OCR) are
  fallbacks. Each fallback records why MarkItDown was insufficient.
- Keep MarkItDown plugins, cloud document-intelligence services and any other
  networked conversion path disabled unless the human approves that exact use.
- If the output is empty, garbled or misses legally relevant visual content,
  fall back to stdout-only extraction, approved visual review or OCR through the
  extraction queue (`docs/extraction.md`). Mark the snapshot
  `needs_review: true` with a `confidence` that says why (for example
  `requires_visual_review_no_text_layer`). An incomplete OCR text is never
  silently promoted to `confirmed`.
- Keep unresolved or weakly extracted rows visible in a dated semantic-audit
  index page instead of marking them confirmed.
- Source bytes and extracted text have different SHA-256 hashes; record both and
  never compare them with each other.

Field rules learned from Russian enforcement and court documents (apply them,
and extend `wiki/document-registry-schema.md` when you meet a new case):

- For FSSP/Gosuslugi forms, the answer after `Что вы хотите?` can override the
  coarse registry kind when it clearly states the requested action. `Подать
  жалобу на действия или бездействие пристава` and `Обжаловать постановление
  пристава` mean `document_kind: жалоба`, `semantic_role: complaint`.
- Take `target_authority` from the block after `Заявление рассмотрит` or
  `Обращение рассмотрит`. Keep the authority name separate from its postal
  address.
- For a court complaint addressed to a chair or other named role, put the court
  in `target_authority` and the role in `target_addressee`.
- Do not put an enforcement-proceeding number into `registration_number` unless
  the document itself is the enforcement act. Use `related_enforcement_number`.
- Do not treat 10-digit numbers in payment details as `submission_number`.
  Numbers next to `ИНН`, `КПП`, `ОКТМО`, `УИН` or recipient bank details are
  financial identifiers unless the document separately calls them filing or
  submission numbers.
- A `постановление о возбуждении исполнительного производства` is a foundational
  chain document: `procedural_role: начальный_документ`,
  `semantic_role: enforcement_act`, `outcome: enforcement_opened`; use
  `target_person` for the debtor.
- For FSSP `постановление` documents keep the bottom metadata separately:
  `fssp_document_identifier` from `Идентификатор`, `fssp_enforcement_identifier`
  from `Идентификатор ИП`, `fssp_enforcement_number` from `Номер ИП`,
  `fssp_document_type` from `Вид документа`.
- A response of type `O_IP_RES_COMPLAINT` is `document_kind: постановление`,
  `procedural_role: входящий_ответ`, `semantic_role: substantive_response`;
  derive `outcome` from the operative part and map refusal language to `denied`.
- A response may decide a separate, earlier request in addition to its main
  result. Record that item separately.
- A registration notice or a covering letter that only forwards a document does
  not close the full result.
- Extract complaint subject, challenged acts, demands and legal grounds into the
  `## Semantic Audit` section.
- The date of a certificate's issue, the period it covers, the date a form was
  printed and the date of the act it reports are different dates. Record the
  document's own date as `document_date`.

## Legal text versus service notes

Text that goes into a filing contains only legally relevant circumstances,
arguments, norms and demands. Working remarks stay out of it.

- Do not describe attachment packaging, total page counts, where the text will be
  pasted, how it was prepared, quote-adaptation, character-limit checks, the use
  of AI or other editorial actions inside a filing. Those belong in your message
  to the human and in working notes.
- In an online form do not repeat the attachment list that the upload section
  already carries, unless the form or the procedure requires it in the text. A
  procedurally required attachment list is short and standard.
- Check the actual composition of attachments separately and remove service
  remarks in the final read-through. Keep the words, meaning and requisites of a
  quoted norm; never present a paraphrase as a direct quotation.
- Online-form text goes into form fields: start with the subject and
  circumstances, then the reasoning and the demands, without a letterhead,
  greeting, document title or introduction. Requisites go in their own fields.
  Respect the stricter of the platform limit and the field limit (the FSSP
  section of Gosuslugi has been observed to accept up to 10,000 characters per
  field; verify before relying on it). Court structure is not relaxed by this
  rule.
- Use the legal-drafting skill when preparing or editing Russian legal
  documents and the self-review skill before finalising (see `docs/skills.md`).

### Configurable drafting policy

The following are house preferences, not law. The shipped defaults are listed
here so the choice stays visible; the drafting skill reads the same values.
Ask the human before changing them, and never present them as a legal
requirement.

| Policy | Shipped default | Notes |
|---|---|---|
| Font colour in legal documents | Black only (RGB 000000), including headings, headers/footers, links and every Word style; remove theme-colour bindings and check the OOXML and the PDF. | Some bodies reject coloured text. Adjust if your court or form says otherwise. |
| Approval order for documents | Agree the theses first, then prepare an editable Word file for review and approval, and create the PDF only after the human explicitly approves the final Word file. No interim PDFs for layout checks before approval; check text, styles and OOXML, and inspect in Word when possible. PDF checks apply at the final stage. | Agreeing theses is not approval to create a PDF. |

## Recent filing check

Before preparing a repeat legal request, and immediately before any new filing,
inspect the accessible documents, canonical records and confirmations for the
last N calendar days, including today (default `N = 10`; configurable). Record
the latest filing date and number, the competent recipient, the specific
challenged act or omission, the case or proceeding number and the requested
relief.

- Compare substance and competence. A shared case or proceeding number alone does
  not prove duplication. Drafts, signed files and presumed deadline controls are
  not independent proof of submission.
- Silence after one or two days is not a ground for repetition or for a finding
  of unlawful delay. The window detects duplicates; it is not a universal legal
  response deadline and not permission to repeat on day N+1.
- A repeat needs a separately verified ground: expiry of the applicable term
  after competent receipt or registration (taking extensions and suspensions into
  account); a new act or material fact; an incomplete substantive answer; or an
  independent procedural deadline. Explain how the new request differs from the
  recent one and verify the current rules.
- If the same demand was recently filed and no new ground exists, keep it under
  control and do not send it again. Resolve uncertain prior-filing evidence
  first; unavailable evidence is not proof of no filing. Do not block distinct
  relief merely because the same case or proceeding is involved.
- This check creates no filing authorisation.

### Channel spacing (configurable example)

Some portals throttle or reject quick successive submissions. There is no fixed
interval in this schema. If the vault owner wants a minimum gap between actual
submissions, it is the profile parameter `fssp_submissions.min_interval_minutes`
in `config/profile.yaml` (empty or `null` = none); the skills read it and the
tools do not. Keep any per-channel observation in the playbooks
(`docs/playbooks/`), never as a global rule. In the original practice the gap
applied to actual submissions in the FSSP section of Gosuslugi, shared across all
authorised FSSP queues; court-site submissions and submissions in other
Gosuslugi sections did not start or shift that clock. Drafts, signing, delivery,
registration and status changes of an existing submission are not new
submissions. The original owner's value is an example in
[`docs/playbooks/owner-examples.md`](docs/playbooks/owner-examples.md), not a
legal constant.

## Deadline control workflow

This workflow is mandatory. Trigger it when an outgoing `жалоба`, `заявление`,
`ходатайство`, `обращение`, `запрос` or `иск` is finalised as a document (drafted,
complete, ready to send), not only when filing is independently confirmed. Create
the control point in the same session in which the document is finalised; do not
batch it for later.

### Filing clock policy (configurable)

`registry/deadline-policy.json` declares the clock. Two values exist:

- `clock: confirmed_filing_only` (**the default in `templates/vault/`**): nothing
  is assumed. The internal clock starts only from a confirmed filing (a deadline
  record with `filing_status: confirmed` and a `filing_date`) or from an explicit
  `filing_date_override` given by the human. Until then the control point has
  `filing_status: unknown`, no control date, and asks the human whether the
  document was filed.
- `clock: document_date_as_filing` (**opt-in house policy**; the fictional demo
  vault switches it on and labels it as an example): for **internal** control the
  document date is the filing date, unless the human supplies
  `filing_date_override` or says the document was not filed. Rationale: much
  outgoing correspondence (letters to chairs, departments, commissions, other
  non-portal channels) leaves no independent confirmation, so "unknown" is a
  poor default for that owner. An agent must not switch a vault to this clock on
  its own; the person owning the vault decides.

Any other value is rejected. The consequences below hold for both clocks and are
fixed:

- The result is an **internal control reminder**, not a statutory deadline.
- A presumption (clock `document_date_as_filing`) creates a control point, not
  proof of submission. Store `filing_status: presumed` until a receipt, portal,
  registration or delivery record supports `filing_status: confirmed`. Under
  `confirmed_filing_only` the status stays `unknown` instead.
- Registration or forwarding does not move or reset the internal clock
  (`registration_resets_clock: false`, `forwarding_closes_control: false`).
- It is not a claim that every statutory legal trigger equals filing. The
  statutory clock starts on its own trigger (for example competent receipt or
  registration), which needs its own evidence.
- A person who wants the presumption sets `clock: document_date_as_filing`
  knowingly; one who does not keeps `confirmed_filing_only` and accepts the
  visible `unknown` filing status. Both clocks are implemented by the tools.

### Steps

1. Classify the outgoing document into one `deadline_type`. Base periods are
   defaults encoded in the tools; verify them against current law before stating
   them as legal conclusions (policy `verified_on` / `review_by`):
   - `фссп_жалоба`: complaint in the subordination procedure against an act,
     action or inaction of a bailiff (ст. 123-127 ФЗ №229-ФЗ). Base: 10 working
     days (ч. 1 ст. 126, ч. 2-3 ст. 15). Do not invent a part 3 of ст. 126, do not
     apply an old empirical day-count and do not automatically double it.
     Suspension under ч. 3 ст. 124 is a separate event.
   - `фссп_ходатайство`: request for enforcement actions (ч. 5 ст. 64.1; 10
     working days).
   - `обращение_59фз`: appeals outside ФЗ №229-ФЗ, such as to a qualification
     board, a judicial department or a court chair, where that regime applies.
     Base: 30 calendar days (ст. 12 №59-ФЗ); an extension needs its own source.
     Prosecutor appeals follow the prosecutor's instruction (30 days, or 15
     where explicitly classified). Criminal and disciplinary procedures need
     separate rules; do not treat every submission to a qualification board as
     59-ФЗ.
   - `судебное_ходатайство`: motion in a case already accepted. No fixed day
     count: anchor on the next hearing date or on the cure deadline actually
     written in the relevant `определение`. Read it; do not assume a default.
   - `процессуальный_срок_дела`: terms for the court to examine a case. This is a
     "check status" point, not a "response overdue" alarm.
   - Other types appear in practice (`ручной_контроль`,
     `процессуальный_срок_обжалования`, `частная_жалоба`,
     `судебный_срок_устранения_недостатков`, `судебное_заседание`,
     `судебное_извещение`, `фссп_жалоба_эскалация`). Unknown rules stay visible
     for review; the tool fails closed to `review`.
2. Compute the internal control from the filing date. The day count starts the
   next day; distinguish working days from calendar days. On the last day the
   status text is `Срок сегодня`; after it, `Просрочен контроль`. This is a
   control state, not a finding of unlawful inaction. Registration and forwarding
   are not a substantive answer. Where no external deadline is confirmed the
   policy's `fallback_internal_control` applies (shipped default: 14 calendar
   days); say in every answer, record and calendar text that this date is an
   internal control reminder, not a statutory deadline. Working-day arithmetic needs a verified production calendar for the
   year (the shipped policy lists the verified years and the decrees in
   `calendar_sources`; norm references stay `not_verified` until checked); a year the tool does not know yields a visible error, not a guess.
   Historical dates in the registry stay unchanged; derived assessments carry the
   new calculation.
3. Only with separate explicit authorisation, create a calendar event for the
   control point (if you have a calendar connector). It names the authority, the
   document, the legal basis, the filing date and the computed control date, and
   states the next action so it can be acted on without reopening the source.
   Without authorisation or a connector, leave `calendar_sync_status: pending`
   and prepare the payload only. Mark `synced` only after the connector returns a
   real event ID and store that exact ID. Several controls may share one event.
4. For a `фссп_жалоба`, additionally prepare a later escalation control a few
   days after the primary one. It names the specific next authority up the
   subordination ladder for that chain and states that a complaint about
   inaction of that authority is due if no response has arrived. Keep the
   ladder per chain in the chain registry's next action, not in this file.
5. Record the same control date and deadline type on the document's snapshot or in
   a dated `response-deadline-registry` page, linked to its `document_id`, so
   the calendar event and the durable record never drift apart.
6. Log the new control point in `wiki/log.md` under the same entry as the filing
   ingest, not as a separate line.

Never auto-close a deadline. Closing needs an incoming response, a procedural act
or an explicit human instruction (see the control-action rules below).

## Local graph registry

The graph registry is the operational model for linked documents. Input
ownership is explicit:

- `raw/` is immutable legal evidence.
- `wiki/document-snapshots/` is the canonical human-readable document layer.
- `wiki/document-relationship-index.md` is the canonical source of directed
  relation assertions.
- `wiki/procedural-chain-registry.md` is the canonical source of chain identity,
  status and next action.
- `wiki/file-variant-index.md` is the canonical physical-variant layer and a
  build input. It binds `FILE-*` to an existing `DOC-*` and never creates a
  document. Rows without a `DOC-*` stay a review queue.
- `registry/deadlines.jsonl` is the canonical structured control-point layer.
- `registry/control-actions.jsonl` is the append-only decision history.
- `derived/` is generated by the tools only; never edit it manually.

### Relationship rules

- One `REL-*` is one directed assertion `source -> target` with a type, a chain
  or an explicit no-chain marker, an anchor, a confidence, a review status and
  evidence. Never reuse a `REL-*` ID for a different source, target, type or
  chain; the builder fails on that conflict.
- Direction: `responds_to` points from the answer to the outgoing request;
  `challenges` points from the complaint to the challenged act.
- Use a direct procedural type (`challenges`, `responds_to`, `cancels`,
  `appeals_or_challenges`, `addresses_act`, `appeal_determination_on`, `appeals`,
  `requests_action`, `follows_up`; the list is in
  `wiki/document-registry-schema.md`) only where the source supports it.
- Use `references` (or another context type) for shared numbers, background or
  evidence that does not prove causality. Context links are not traversed as a
  response chain. Never infer `responds_to`, `challenges` or an appeal merely from
  a common case or enforcement number.
- A target may be a document, court-case number, enforcement proceeding,
  submission or other external reference. Do not fabricate a `DOC-*` to make a
  relation look complete.
- Keep `candidate_review`, `needs_source_review` and rejected relations; do not
  promote them without source evidence. A wrong assertion is not retyped: keep it
  with status `rejected_false_positive` and add a new `REL-*` for the corrected
  fact.
- A confirmed answer to a request shows that the answer belongs to it; it does
  not by itself close every requirement of the request.

### Chain rules

A chain is an operational process view, not proof that every member causes every
other member. A document may belong to several chains. Keep anchor, subject,
status and next action in the chain registry. `chain_subject` is required.

### Deadline and control-action rules

- Every control point is one line in `registry/deadlines.jsonl`: one valid JSON
  object per line, one immutable `deadline_id` per point (`DL-YYYY-NNNNNN`).
  Required fields: `deadline_id`, `title`, `document_ids`, `chain_ids`,
  `deadline_type`, `deadline_status`, `filing_status`, `control_date`,
  `calendar_sync_status`, `calendar_event_id`, `needs_review`.
  `filing_status` is one of `confirmed`, `presumed`, `not_applicable`, `unknown`.
- A control point may be an internal reminder (`ручной_контроль`) with
  `filing_status: not_applicable`. Mark its nature in `control_date_kind`
  (for example `internal_reminder`) so nobody reads it as a statutory deadline.
- `registry/control-actions.jsonl` is append-only: never edit or delete a
  historical event to make a task look resolved. Event types: `created`,
  `updated`, `candidate_linked`, `candidate_rejected`, `response_confirmed`,
  `completed`, `reopened`, `deadline_overridden`. `completed` and
  `response_confirmed` require a `supporting_document_id`; `candidate_linked`
  requires a `candidate_document_id`. A candidate response is not substantive
  until a reviewed `response_confirmed` event records its supporting document.
- Dashboards and CLI queues are triage aids. Open the snapshot and the evidence
  before stating that a deadline was missed, that no response arrived or that a
  document was not appealed. Do not infer a court instance, an administrative
  hierarchy, a filing or a missed deadline from a shared number or a filename.
- Do not delete historical relations, stale paths, rejected candidates or
  calendar IDs to make reports look clean.
- Registration times and dates carry a time zone (the policy field `timezone`);
  a legal day is judged in that zone and notification texts in the calendar's.

Build and verify with the tools (`docs/tools.md`): rebuild the graph after
changing a canonical input, read the manifest, and report coverage gaps rather
than suppressing them. Non-zero coverage gaps are audit queues, not a reason to
invent links.

## Query workflow

1. Read `wiki/index.md` first.
2. Read only the relevant wiki pages and, when needed, raw sources.
3. Answer with citations to wiki pages and, when useful, logical raw paths.
4. If the answer is durable analysis, ask whether to file it back into `wiki/`
   unless the human already asked for that. Filed answers get a `query` log entry.

## Lint workflow

Periodically inspect the wiki for contradictions between pages, stale claims
superseded by newer sources, orphan pages with no inbound links, important
concepts mentioned without their own page, missing cross-references, and gaps
that need more sources. Also check registry hygiene: `DOC` ids in the variant
index that have no snapshot, relations whose source or target page is missing,
snapshots whose `variant_ids` or `relationship_ids` do not resolve, deadlines
pointing to unknown documents, `synced` calendar rows without an event ID, and
`presumed` filings described as confirmed. Append lint results to `wiki/log.md`.
Make direct fixes only when they are unambiguous and within the existing schema.

## Tooling

Do not add embedding-based RAG, vector databases, MCP servers, search tools or
custom scripts to a vault by default. The default navigation is
`wiki/index.md` plus plain-text search. The toolkit's own optional tools
(`docs/tools.md`, `docs/extraction.md`) build a local SQLite/DuckDB graph, a
full-text index and an extraction/OCR queue from the Markdown and JSONL inputs;
they are generated copies and never replace the canonical inputs. If the wiki
outgrows `wiki/index.md`, propose an optional local search tool before installing
or generating anything.

## Working on the toolkit itself

When you change the toolkit (tools, skills, templates, docs) rather than a
vault: use a feature branch, keep documentation and tests in the same change,
record meaningful behaviour changes in the commit message and the matching doc, never commit real case
data (names, case or proceeding numbers, addresses, phones, e-mails, scans,
registries, logs, receipts), and run the privacy scanner
(`scripts/privacy/scan_repo.py`) before committing. Report verification as
command, then observed result, and say what you did not verify.
