# Document templates (Russian)

Generic templates for the outgoing document types that were actually used in
practice in the process this repository was ported from. Each template body is in
**Russian** because the documents go to Russian courts and bodies. Each file starts
with an **English header**: what the document is for, when to use it, who it goes
to, the fields, and cautions.

These are drafting aids, not legal advice. Every norm named in a template is an
anchor to re-check against the current edition on the filing date. Nothing in them
is a real filing: all names, numbers and facts are placeholders.

## How a file is laid out

1. English card: purpose, channel, fields, format notes, cautions.
2. A horizontal rule.
3. Russian body with `{{PLACEHOLDERS}}`. Replace every one. A leftover `{{` means
   the document is not finished.
4. Short Russian notes in italics, in parentheses, mark optional or conditional
   parts. Delete the notes before the document leaves the vault.

## Inventory (from real usage)

The selection comes from a review of the source process's outgoing-document
folders. The most used kinds were motions (ходатайства), complaints (жалобы),
fee-related motions, applications, administrative claims, access requests and
supplements.

| Template | Kind | Channel |
|---|---|---|
| [fssp-complaint-subordination.md](fssp-complaint-subordination.md) | Жалоба в порядке подчинённости (ФССП) | Госуслуги form, or Word for upload |
| [prosecutor-complaint.md](prosecutor-complaint.md) | Жалоба или обращение в прокуратуру | Госуслуги form |
| [access-motion-electronic.md](access-motion-electronic.md) | Ходатайство об ознакомлении с материалами дела в электронном виде | Court portal |
| [copies-request.md](copies-request.md) | Заявление о выдаче копий | Court portal |
| [court-chair-complaint.md](court-chair-complaint.md) | Обращение к председателю суда об организации работы | Court portal or citizens'-appeal form |
| [administrative-claim-omission.md](administrative-claim-omission.md) | Административный иск об оспаривании бездействия (КАС РФ) | Court portal |
| [court-fee-motion.md](court-fee-motion.md) | Ходатайство о предоставлении отсрочки, рассрочки или уменьшении госпошлины | Court portal, with the claim |
| [appeal-supplement.md](appeal-supplement.md) | Дополнение к ранее поданной жалобе | Court portal |

Working documents (not sent anywhere):

| File | Use |
|---|---|
| [theses-for-approval.md](theses-for-approval.md) | The sheet you give the owner at gate 1 |
| [qa-checklist.md](qa-checklist.md) | Approval and QA checklist, generalised from the owner's |
| [formatting.md](formatting.md) | Word layout specification used by all templates |

Not covered: complaints to judicial qualification collegiums (ККС), requests to the
Judicial Department, and acceleration applications. They were used but rarely;
candidates for later.

## Using a template

1. Run the process in [`docs/playbooks`](../../docs/playbooks/README.md) up to
   gate 1. Do not write a document before the owner approved the theses.
2. Copy the template. Never edit the template in place.
3. Fill in placeholders from primary sources. Keep any list of facts you must not
   include (names, details) in your private vault rules and check the whole text
   against it, including the letterhead and footers.
4. Build the `.docx` with the specification in [formatting.md](formatting.md).
5. Go through [qa-checklist.md](qa-checklist.md). Then independent review, then
   gate 2.

## Rules baked into every template

- One document, one subject, one version.
- Fact, then norm, then legal conclusion.
- Neutral, affirmative wording; no evaluative adverbs; no characterisation of people.
- Demands mirror the grounds, numbered from 1, each one procedural.
- Documents named by kind, date, author and number (if one exists). No vault IDs.
- `№` is the Cyrillic numero sign. No stylistic long dashes.
- Time of day is not given in the text unless the law requires it.
- No notes about preparation, packaging, AI or quotation changes in the text.
