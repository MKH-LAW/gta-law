# Approval gates and quality assurance

**English** · [Русский](../ru/playbooks/03-approval-and-qa.md)

The process has three owner approvals and one independent review. They exist
because a legal text, once signed and filed, cannot be quietly corrected.

## Gate 1: theses

Before any full text is written, the agent presents **theses**: short, numbered
arguments, each with its document, its fact, its norm and the exact relief asked.

For every thesis the agent shows the chain:

> concrete document → action or omission and its date → what the applicant already
> did and the result → exact duty and norm → how the facts diverge from the duty →
> evidence and the remaining gap → consequence for the applicant → demand to the
> competent addressee

Rules for theses:

- Each claim has a norm or a document behind it. A claim with neither is removed.
- Weak, overlapping or easily refuted points are cut, or marked weak with the fact
  that would make them stronger. The aim is an honest assessment, not the largest
  number of alleged violations.
- Separate the applicant's own assertion, a documented fact, a body's statement,
  a conclusion and the unknown. Case number, file name, a passed signature check
  and a sent receipt prove none of acceptance, consideration or content.
- Check the last ten days of filings to the same addressee first
  ([monitoring](04-monitoring-and-repeat-filings.md#duplicate-check)).
- The owner approves, edits or rejects each thesis. Approval of theses allows a
  Word draft. It does **not** allow a PDF, signing or filing.

A thesis sheet template is in
[`templates/documents/theses-for-approval.md`](../../templates/documents/theses-for-approval.md).

## Gate 2: the exact Word version

1. The agent builds the draft in **Word (.docx)** from a template in
   [`templates/documents/`](../../templates/documents/README.md).
2. **Independent self-review** (below) runs before the owner sees it.
3. The owner reads the Word file and approves **that specific version** in writing.
   Record the file name and SHA-256 of what was approved.
4. Any substantive edit after approval returns to this gate. A "technical"
   conversion must not smuggle a text change.

**Why Word first, PDF last.** Word is what the owner can edit and read. A PDF
invites premature sign-off and, once signed, freezes errors. In the source process
no PDF, including a "preview" PDF, was made before the final Word was approved.
Visual checks at the Word stage are done in Word itself.

> Owner-specific exception (example only): the original owner skipped Word for
> bailiff complaints entered directly as text in a Госуслуги form. See
> [owner examples](owner-examples.md). The default here is the full Word step.

## Gate 3: signing and filing

- The owner approves the PDF made from the approved Word, after the agent has
  compared page count, text and layout against the Word file.
- The owner personally signs in Госключ.
- The owner personally files, or explicitly instructs a named action for a named
  document. See the [README](README.md#read-this-first), point 1.

## Independent self-review

A separate pass, run **after drafting and before the owner reads it**, by a fresh
context: another agent session or a review skill (`russian-legal-self-review`),
not the one that wrote the draft. The reviewer receives the theses, the
approved template, the primary documents and the draft. It does not receive the
drafter's reasoning, so it cannot only agree with it.

The reviewer checks, and reports problems rather than fixing them silently:

- Every norm: exists, correct part and point, current edition on the filing date,
  content matches the point being made, not transferred from a different code
  (ГПК, КАС and АПК are not interchangeable).
- Every number, date, addressee and document name against the primary source.
- Facts vs. conclusions: no conclusion stated as an established fact; no
  "document does not exist" where only "not received" is shown.
- Demands mirror the grounds: no demand without a ground, no ground without a
  demand (or an explicit reason it is mentioned).
- Terms: one term per role throughout (истец, административный истец, заявитель);
  defined abbreviations used consistently.
- Style: neutral, no evaluative adverbs, no colloquial links, no characterisations
  of people, no threats.
- Text meant for a portal field contains no packaging notes, no remarks about
  preparation, quotation or character substitution, and no description of how
  the text is placed in the form.
- Internal identifiers (vault IDs and similar) do not appear in the legal text.
  Documents are named by kind, date and author, plus their number if one exists.
- Recent filings: no duplicate of a filing from the last ten days without a new
  ground.

The result is a short written report. Unresolved points go to the owner with the
question that decides them.

## Approval and QA checklist

Use the full checklist in
[`templates/documents/qa-checklist.md`](../../templates/documents/qa-checklist.md).
It is the generalised version of the checklist the owner used before every
document left the vault.

## Cleaning up after yourself

Agents that open Word or another application for a document close it when done.
A leftover lock file can block moving or renaming the source later. This is a
small habit that cost time in the source process.
