# Playbooks: from an incoming document to a monitored filing

**English** · [Русский](../ru/playbooks/README.md)

> Language: English. Names of Russian bodies, portals, forms and documents stay in Russian.

These playbooks describe a working process for handling your own legal matters
in Russian courts and with Russian state bodies using an AI agent (Claude Code,
Codex) over a local vault. The process was used for roughly three years by one
owner on real matters. What is written here is the **procedure only**. No case
facts, names, numbers or filings are included.

## Read this first

1. **Agents never sign, file or send on their own.**
   - Signing (УКЭП in Госключ) is always your personal act on your own device.
   - Filing or sending (pressing "Отправить" on a portal, uploading to a court,
     emailing a body) is your act. The default behaviour of an agent in this
     repository is to prepare, check and **stop before the submit step**.
   - If you choose to let an agent drive a portal page for one specific
     document, that is a decision you make per document, in writing, in the
     current session. Nothing here grants it in advance, and a past approval
     never carries over to the next document.
2. **This is not legal advice.** Norms change. Every article cited in these files
   or in the templates is an anchor to re-check against the official text on the
   date you use it. [Legal anchors](legal-anchors.md) lists what was checked and
   when (last verified 2026-11-29, secondary copies only).
3. **Portals change.** Every statement about a portal screen is a historical
   observation with a month attached. Re-verify on the live portal before you
   rely on it. A screen that no longer matches is a reason to stop, not to
   improvise.
4. **Each event is its own fact.** Prepared, approved, signed, sent, received,
   registered, under review and decided are different events. Recording one never
   sets another. See [status model](02-status-model.md).
5. **Owner-specific habits are examples, not rules.** Some practices (form-validator
   workarounds, fixed intervals between submissions, a presumed filing date, text
   restrictions) came from one person's circumstances. They are collected in
   [owner examples](owner-examples.md) and labelled as such. Adopt one only as an
   explicit setting of your own.

## Contents

| File | What it covers |
|---|---|
| [01-process.md](01-process.md) | End-to-end process, 15 stages, who does what |
| [02-status-model.md](02-status-model.md) | Status ladder, evidence for each rung, what it does not prove, unknown-outcome handling |
| [03-approval-and-qa.md](03-approval-and-qa.md) | The three approval gates, independent self-review, Word then PDF rule |
| [04-monitoring-and-repeat-filings.md](04-monitoring-and-repeat-filings.md) | Receipt, registration, consideration, result; deadline controls; duplicate and repeat-filing checks |
| [channel-matrix.md](channel-matrix.md) | One table across all channels: confirmed actions, manual steps, confirmations, last observed |
| [channels/fssp-gosuslugi.md](channels/fssp-gosuslugi.md) | ФССП via Госуслуги |
| [channels/prosecutor-gosuslugi.md](channels/prosecutor-gosuslugi.md) | Прокуратура via Госуслуги |
| [channels/sudrf-gas-pravosudie.md](channels/sudrf-gas-pravosudie.md) | Суд.РФ / ГАС «Правосудие» |
| [channels/remote-access-to-case-materials.md](channels/remote-access-to-case-materials.md) | Remote access to case materials |
| [channels/gosklyuch-signing.md](channels/gosklyuch-signing.md) | Госключ signing: hash, `.sig`, portal check vs independent check |
| [legal-anchors.md](legal-anchors.md) | Articles cited, what was checked, last verified date |
| [owner-examples.md](owner-examples.md) | Labelled examples of one owner's workarounds |

Document templates (Russian, with English headers) are in
[`templates/documents/`](../../templates/documents/README.md).

## How the pieces fit

```
incoming document ──► vault (extraction, classification, graph, deadlines)
                         │
                         ▼
          analysis ──► theses ──► [owner approval 1]
                                      │
                       template ──► Word draft ──► independent self-review
                                      │
                                [owner approval 2: exact Word]
                                      │
                                PDF from approved Word
                                      │
                    [owner signs in Госключ]  (hash + .sig + portal status)
                                      │
                            [owner files on the channel]
                                      │
                 record receipt ──► monitor ──► result ──► back into the vault
```

Square brackets are human acts. Everything between them is agent work that you
review.

## Conventions used in these files

- **Historical** marks an observation of a real portal or workflow at a stated
  month. It is evidence that something worked once, not a promise.
- **Confirmed action** means the owner's records showed a receipt or portal
  confirmation for it at that time.
- **Manual step** means a human must do it. The agent prepares and waits.
- Placeholders such as `{{CASE_NUMBER}}` or `NNNN` stand for real values you supply.
  Nothing in this repository is a real case, party or number.

## Known gaps

- No independent cryptographic verification of signatures is part of the ported
  process. See [Госключ signing](channels/gosklyuch-signing.md).
- No portal client or browser automation is shipped. Portal behaviour is
  described so a human, or an agent working with a human present, can follow it.
- Calendar synchronisation of deadline controls existed only partly in the
  source process and is not specified here beyond the principle that a control
  is not a statutory deadline.
