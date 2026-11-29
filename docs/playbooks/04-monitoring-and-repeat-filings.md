# Monitoring, deadline controls and repeat filings

**English** · [Русский](../ru/playbooks/04-monitoring-and-repeat-filings.md)

## What to watch, in order

For each filing, move down the [status ladder](02-status-model.md) and record
each rung only when you hold its evidence:

1. **Received.** The portal may show a status such as "Заявление получено
   ведомством". Record the status text and the date you saw it.
2. **Registered.** Look for a registration number or a notice from the body. In
   the source process this often arrived days later, in a different place
   (a notification, a letter), and sometimes under a different number than the
   portal submission number. Keep both numbers and link them. Do not assume they
   are the same.
3. **Under consideration.** A status or a notice. For court filings, whether a
   claim was accepted for proceedings is shown by the court's own act or case
   card, not by the submission being registered or the signature check passing.
4. **Result.** A decision or reply. Save it as a document, hash it, register it,
   and link it to the filing with the quoted basis. A forwarding letter, a
   "received" notice, an interim suspension and your own supplement are not the
   result.

A result is not the end. "Response received" moves you to assess whether the
demand was met, whether it was executed, or whether a new ground to appeal exists.

## How to check

- Prefer the most direct source: the body's own portal or letter. Court status
  reconciliations used the court's public site (`sudrf.ru`) lists and expanded
  histories, then downloaded the primary PDF acts, hashed them and read them.
- A list view is thinner than an expanded history. Record which one you read and
  the boundary of the check ("list checked, histories opened for these N items").
- A portal's general status does not disclose the legal result. Do not erase a
  substantive result from a court act because a portal shows only a generic
  state.
- Respect access limits you have been told about. If a site is unreachable from
  where you are, do not change network settings or open workarounds to reach it.
  Record the gap with the date and which filings it leaves unchecked.
- A check pass should leave an item-by-item register with the source of each
  observation and its date. Mark everything older than the pass as historical.

## Deadline controls

Two different things:

- **Statutory deadline**: set by law from a trigger event. Needs the trigger
  established (date of receipt or awareness, date of registration, date of the act),
  the applicable norm, how days are counted (calendar or working), and any
  suspension or extension. Do not announce a violation from an internal date.
- **Internal control date**: your own reminder to check, for example "30 days
  after the document date, check for a reply". Label it internal in the vault and
  in any calendar entry. When the law's trigger is unknown (for example the date a
  body registered your filing), say so; do not invent the date.

Practical rules from the source process:

- Create the control the moment a document is finalised, in the same session.
- A control is closed by a primary document, not by a candidate match, a
  forwarding letter or silence.
- Several controls on one matter stay separate; do not collapse them.
- A calendar event counts as synced only when you hold the event ID the calendar
  tool actually returned. A prepared payload is not an event.
- Use one timezone for display (the source process read statuses in Europe/Moscow)
  and write it down.

## Duplicate check

Before preparing a repeat request, and immediately before any new filing, review
what was sent in the last **ten calendar days** (including today). Record for each:
latest filing date and number, addressee and its competence, the specific act or
omission challenged, case or enforcement number, relief requested.

- A shared case or enforcement number alone is **not** duplication. Compare
  substance and addressee. Distinct relief is not blocked merely because the
  number is the same.
- Drafts, signed files and presumed controls are not proof of submission. If it is
  uncertain whether something was filed, resolve that first. Unavailable evidence
  is not proof that nothing was filed.
- The ten-day window finds duplicates. It is **not** a legal waiting period and
  not permission to repeat on day eleven.
- No answer after a day or two is not a ground for a repeat or for an
  unlawful-delay claim.
- A repeat needs a ground you can state and check: the applicable term has expired
  counted from competent receipt or registration, with any extension or
  suspension taken into account; a new act or a new material fact; an answer that
  does not decide the question asked; or an independent procedural deadline. Say
  in the new filing what differs from the earlier one.
- If the same demand was recently filed and nothing new exists, keep it under
  control and do not send it again.

## Repeat, escalate or wait

| Situation | Usual action |
|---|---|
| Recently filed, no answer, term not expired | Wait; keep the control |
| Term expired, no answer, registration known | Prepare a follow-up or a complaint to the superior body; run the duplicate check |
| Answer that does not address the question | Prepare a complaint on the answer; quote the unanswered point |
| Answer forwarded to the body whose conduct is complained of | Check the rule against forwarding such a complaint to that body before arguing it; do not assume a violation |
| Court access request unanswered | See [remote access](channels/remote-access-to-case-materials.md): complaint to the court chair is a separate document with its own basis |
| Technical rejection of an e-filing | Find what exactly was rejected and why before filing again; do not carry one rejection's reason over to another filing without evidence |

## What monitoring must not conclude

- "Registered" is not "decided". "Service rendered" or "satisfied" on a portal is
  not proof of execution.
- Failure to receive an answer is not proof that no check was made.
- A forwarded complaint is not proof that it was received or considered.
- A court's lateness, a technical rejection, or a missed term is not by itself
  misconduct of a judge, and a complaint about it does not replace procedural
  appeal or a request for the act's copy.
