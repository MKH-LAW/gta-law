# Status model: eight separate events

**English** · [Русский](../ru/playbooks/02-status-model.md)

A filing is not "done" at one moment. Each rung below is a separate event with
its own evidence. Recording one rung **never** sets another. This is the most
common source of wrong conclusions in practice: a passed signature check read as
"the court accepted the claim", or a sent confirmation read as "the body
registered it".

## The ladder

| # | Event | Who does it | Evidence to keep | What it does **not** prove |
|---|---|---|---|---|
| 1 | **prepared** | agent | Draft file in the vault | That it is correct or approved |
| 2 | **approved** | owner | A written approval naming the exact version (file name or hash) | That PDF, signing or filing is authorised |
| 3 | **signed** | owner, personally | Signed PDF, detached `.sig`, SHA-256 of both, the signing service's confirmation | That the signature is cryptographically valid, or that anything was sent |
| 4 | **sent** | owner | Portal confirmation or receipt with a submission number; saved screenshot or PDF of it | That the body received, registered or accepted it |
| 5 | **received** | the body (as reported by the portal) | The portal status, with the date you observed it | That it was registered, assigned to an official, or will be examined |
| 6 | **registered** | the body | A registration number or notice from the body, in your hands | That consideration has started or the term has begun, unless the law says registration starts it |
| 7 | **under_review** | the body | A status or notice saying so | Any outcome |
| 8 | **result** | the body | A decision or reply, stored as a document and linked to the filing with the quoted basis | That the demand was met, executed, or that the case is over |

Two checks run beside the ladder. They are **not** rungs:

- **portal_signature_check**: what a portal reported about the signature at the
  time, for example "Проверка ЭП пройдена". Values: `passed`, `failed`, `unknown`.
- **independent_signature_verification**: a cryptographic check you ran yourself
  (certificate chain, revocation, trusted time). Values: `performed` (with tool,
  date, output) or `not_performed`. The ported process did not implement this, so
  `not_performed` is the honest default.

## How the ladder maps to the vault fields

The vault (see `AGENTS.md`, `templates/vault/registry/README.md`) uses its own
field names. The tools read these values; use them exactly.

| Ladder | Vault field | Values |
|---|---|---|
| 1 prepared, 2 approved | `current_status` of the document | for example `draft`; an approved Word version is recorded in the per-filing record, not as a tool status |
| 3 signed | `signature_status` on the **file variant** (never on the document) | `signed`, `unsigned`, `unknown`, `not_applicable`. It says a signature is attached or shown; it is not `portal_signature_check` and not independent verification |
| 4 sent | `filing_status` of the control point | `confirmed` (receipt or record held), `presumed` (internal assumption, see rule 5), `unknown` (including `unknown_outcome` below), `not_applicable` |
| 5 received, 6 registered, 7 under_review | chain `status` and `registration_number`, `submission_number` of the document | chain status `pending_response`, `registered`, `answered`, `answered_denied`, `prepared_not_proven_sent`, `unknown_review` |
| 8 result | a document linked by a relation of type `responds_to` (direct) with review bucket `confirmed`; `response_confirmed` event in `registry/control-actions.jsonl` | relation buckets `confirmed`, `candidate_review`, `needs_source_review`, `rejected_false_positive` |

A vault that does not use the per-filing record below still keeps these fields.
When this page and the tools differ, the tools' names are canonical.

## Rules that follow from the ladder

1. **One rung, one source.** Do not infer a higher rung from a lower one. If the
   only thing you have is "sent", the later rungs are `unknown`, not `no`.
2. **Unknown is not absent.** "I cannot see a reply" differs from "no reply
   exists". Write "not received by me", "not sent to me" and "does not exist"
   as three different statements.
3. **Dates are per rung.** A document date, a signing date, a sending date, a
   receipt date and a registration date are five dates. A deadline is counted
   from the one the law names, not from the one that is convenient.
4. **Registration of a court submission is not acceptance of a claim.** A
   submission number, an accepted signature check and a case number appearing do
   not by themselves show that a claim was accepted for proceedings.
5. **Presumed is a label, not a fact.** If your own rules assume a filing date for
   internal control (see [owner examples](owner-examples.md)), store it as
   `presumed` and never present it as confirmed.
6. **Do not delete history.** When a later check contradicts an earlier record,
   keep both, mark the earlier one superseded, and cite the new evidence.

## Unknown outcome

A page timed out, the session expired, a CAPTCHA appeared, the layout changed, or
the result is unclear. Then:

1. Stop. Do not press the submit control again.
2. Record `sent = unknown_outcome` with the time you noticed and what you saw
   (in the vault control point keep `filing_status: unknown`).
3. Check the portal's own history or the body's list of your submissions, by hand,
   for the exact subject and recipient.
4. If you find it, record it as `sent = confirmed` with the evidence. If you
   verifiably do not, record that and the date you checked.
5. Only then decide whether a new attempt is justified, and note why. A duplicate
   filing can cost more than a delay, because it may be read as repetition and may
   be answered once as a repeat.

Do not work around a CAPTCHA, a rate limit or a security prompt. Report the exact
screen and the unknown fact to the owner and keep your draft as a draft.

## A copyable per-filing record

Keep one record per outgoing document, next to its file in the vault. Plain text
or the vault's own schema is fine. Minimum fields:

```
document:            <type, date, addressee>   (no internal IDs in the legal text itself)
version approved:    <file name, SHA-256>       approved by: <owner> on <date>
pdf:                 <file name, SHA-256>
signed:              <yes/no/unknown>  date: <date>  signing service ref: <number>
signature pair:      <pdf + .sig names>  sha256 of returned pdf equals approved pdf: <yes/no>
portal_signature_check:               <passed|failed|unknown>   (portal, date observed)
independent_signature_verification:   <performed: tool/date/output | not_performed>
sent:                <confirmed|unknown_outcome|no>   submission number: <number>   channel: <channel>
received:            <confirmed|unknown>   evidence: <status text, date observed>
registered:          <confirmed|unknown>   registration number: <number>   date: <date>
under_review:        <confirmed|unknown>
result:              <none|document link + quoted basis>
internal control:    <internal date, label, basis>   (not a statutory deadline)
statutory deadline:  <date and rule, only if the trigger is established>
```
