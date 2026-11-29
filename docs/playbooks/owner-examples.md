# Owner-specific examples (not universal rules)

**English** · [Русский](../ru/playbooks/owner-examples.md)

The process in this repository was shaped by one owner's circumstances,
preferences and instructions. Some of it is useful as an example of a **setting**
you can choose for yourself. None of it is a universal rule, none is legal advice,
and none is a requirement. Each entry says what it was, why it existed, and what
to weigh before you adopt it.

Treat each as a line in your own configuration. If you adopt one, write it into
your vault rules with a date and your reason.

---

## Minimal access petition

**What.** For a plain petition to read the case file electronically, the owner
excluded: personal circumstances, case identifiers beyond what the form needs, the
history of earlier rulings, a list of material types, an explanation of why
personal attendance is not possible, and any attachments.

**Why.** The owner wanted the shortest possible petition and a single request.

**Weigh.** A court may need more in some proceedings. If a mandatory form field or a
rule requires a detail, include it and tell the owner.

## Form-field text limits and punctuation

**What.** For text typed into a Госуслуги form field, the owner worked to 10,000
characters, with a restricted punctuation set (period, comma, colon, hyphen,
dash, slash) and no `№`, quotation marks, brackets or semicolons. A script checked
the text before it went in. Brackets in quotations of legal norms were replaced
with dashes without changing the words.

**Why.** Observed validator behaviour of one form at one time.

**Weigh.** Read the live field limit and what the validator rejects on the day.
A paraphrase must never be presented as a direct quotation.

## Form validator workarounds for an act number

**What.** If a bailiff form's validator rejected the real number of the challenged
act, the owner allowed a minimal change in the field only: shorten it, or replace a
leading zero with 8 or 9. If the document's identifier was missing and the field
was mandatory, the owner allowed zeros. Conditions attached to this permission: the real number was
stated fully in the legal text; the challenged act was attached; the substitution
was recorded in the working notes and disclosed to the owner; if the act could not be
attached, no placeholder was used.

**Why.** A validator that blocked a legitimate complaint.

**Weigh.** This changes what the form says. It is the owner's decision, not a
default. A false value in a field can be read as a misstatement. If you adopt it,
copy all four conditions.

## Fixed interval between submissions

**What.** The owner observed that actual submissions in one Госуслуги section
(ФССП) were spaced by a fixed minimum: 130 minutes (2 hours 10 minutes) in the
latest version of the workflow, 150 minutes (2 hours 30 minutes) in an earlier one.
It is the profile parameter `fssp_submissions.min_interval_minutes` in
`config/profile.yaml`, which `AGENTS.md` refers to; the number is not a rule. The clock ran from the confirmed time of the
last successful send, shared across all queues in that section, rounded up. Court
submissions and other sections did not start or move it. Drafts, signing and
status changes did not count.

**Why.** A precaution. No published limit confirmed it.

**Weigh.** The change between values shows the number was tuned by hand. If you use
a gap, set it as your own setting and write down the basis.

## Presumed filing date for internal control

**What.** When an agent finalised an outgoing document, the owner's rule was: assume
it was filed on the finalisation date for **internal** deadline control, unless the
owner said otherwise. Stored as `filing_status: presumed`, never shown as
confirmed. It could be overridden by `filing_date_override`.

**Why.** Much outgoing correspondence (to bodies without a confirmation trail) left
no evidence at all, so "unknown" was a worse default than "filed when written".

**Weigh.** Useful as a reminder. It is not evidence of sending, and it must not
leak into a filing as a fact. This is the owner's practice, not a default: the
vault template ships `clock: confirmed_filing_only` (nothing assumed), and the
presumption is an opt-in value of the same setting, `document_date_as_filing`
(`registry/deadline-policy.json`; see `AGENTS.md`, "Filing clock policy").

## Ten-day recent-filing window

**What.** Review the last ten calendar days before any repeat filing.

**Why.** Duplicate detection.

**Weigh.** It finds duplicates; it is not a waiting period. See
[monitoring](04-monitoring-and-repeat-filings.md#duplicate-check). The length
is your choice.

## No time of day in filed text

**What.** Never put a time of day or a timezone of an event (sending, receipt,
registration) in the text of a filing. Keep exact times in notes for interval
control. Dates and numbers stay.

**Why.** The owner's preference to avoid a time claim in the document.

**Weigh.** Your matter may call for a time. Use judgement.

## Black font only

**What.** All fonts black (RGB 000000) in headings, footers, links and every Word
style; theme-colour attributes removed; verified in the OOXML and in the PDF.

**Why.** A fixed house style.

**Weigh.** The template ships this. Change it if your court or practice differs.

## No handwritten-signature lines for УКЭП documents

**What.** A document signed with УКЭП ends with a full name and date; no lines or
boxes for a hand signature.

**Why.** The owner's chosen format.

**Weigh.** Check what the destination expects.

## Excluded names and details

**What.** The owner kept a short list of names and details out of all court
documents unless the owner allowed them in a specific document. A reviewer checked the
whole text, including letterheads and footers, against that list. Possible
procedural need for such a detail was reported to the owner separately instead of
added automatically.

**Why.** Privacy.

**Weigh.** You can build the same list. Keep it in the vault's private rules, not in
templates.

## One chosen address in portal forms

**What.** The owner filled form fields and notification addresses from the address
chosen for forms. This was a form-filling rule, not a statement about where the
owner lives.

**Weigh.** Make sure forms and documents do not contradict each other. A portal may
autofill from the profile; read the summary page.

## No Word step for bailiff complaints entered directly in a form

**What.** From 2026-11-19 the owner skipped Word for bailiff complaints that were only
typed into a Госуслуги form. After theses approval and an instruction to file, the
agent prepared and checked text for the form directly.

**Weigh.** The full process (theses, Word, review, approval) is the default here.

## Court-site access limits

**What.** The owner's instruction (2026-10-19): do not open a particular court site
from the owner's location because it required a VPN; use `sudrf.ru` only; do not change network
settings; keep what was already collected with a note of the date and scope.

**Weigh.** Respect access limits you have. Record unchecked scope.
