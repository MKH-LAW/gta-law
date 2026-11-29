# Channel: ФССП via Госуслуги

**English** · [Русский](../../ru/playbooks/channels/fssp-gosuslugi.md)

Complaints, applications and motions to the bailiff service
(судебные приставы) through the Госуслуги service for enforcement proceedings.

**Status of this playbook:** historical. Observed in use through 2026-11. The
portal form changes. Re-verify every screen and every field limit on the live
portal before use.

Last verified: 2026-11-29 (see [legal anchors](../legal-anchors.md)).

## What was confirmed in the source process (historical)

- Agreeing theses, preparing the text for the form, submitting, then checking the
  receipt and the application statuses.
- Complaints of the "в порядке подчинённости" kind (Закон № 229-ФЗ, ст. 123 and
  following) against decisions, actions or omissions of a bailiff, addressed to
  the higher official.
- Applications for documents from an enforcement file, and repeat requests.

**Not confirmed:** that a portable API client works for any account; that a
submission was registered or decided just because the portal showed "получено".

## Who does what

| Step | Owner | Agent |
|---|---|---|
| Choose the challenged act or omission and the relief | decides | proposes in theses |
| Approve theses | **yes** | prepares |
| Write the text | reviews | drafts |
| Open the portal, log in, fill the form | **yes** (or explicitly delegates this one document, see README) | prepares the field texts and a field-by-field sheet |
| Press "Отправить" | **yes** | stops before it |
| Save receipt and statuses | provides screenshot or PDF | records, hashes, updates the vault |

## Before you prepare

1. Read the vault history for the matter: earlier complaints, answers, decisions.
2. Run the [duplicate check](../04-monitoring-and-repeat-filings.md#duplicate-check).
3. Identify the **specific** person or body whose act is challenged, and the
   competent higher official under Закон № 229-ФЗ, ст. 123 (the article names the
   senior bailiff, the chief bailiff of the region and so on, by who took the
   decision). Do not address a complaint to an abstract "department" when the
   conduct belongs to a named official. Do not attribute work distribution to a
   manager without evidence.
4. Establish: the date the act was received or became known, the date of the act
   itself, and the relevant terms: ст. 122 (ten days to file a complaint) and
   ст. 126 ч. 1 (ten days to consider it). Ст. 124 sets the form and content of the
   complaint and, in ч. 1.1, allows filing through the Госуслуги personal cabinet;
   ст. 125 lists the grounds on which the higher official may refuse to consider it
   on the merits (for example a missed term without a restoration motion, or a court
   that already decided a complaint of similar content, ч. 1 п. 4); ст. 127 governs
   the decision on the complaint.
5. Do you have the act? Keep the primary document ready as an attachment.
6. If the applicant did not receive requested materials, rebuild the confirmed
   chain of requests and answers, name each missing document, and state the demand
   for each. "Not received", "not sent" and "does not exist" are three different
   statements. Use the one the evidence supports.
7. Check whether the matter is also before a court. A parallel court case does not
   by itself forbid an administrative complaint. Закон № 229-ФЗ ст. 126 ч. 2 says
   that the court's **acceptance** of a claim challenging the same decision or
   action suspends consideration of the complaint. Whether it applies depends on
   whether the court actually accepted the claim and on the subject of the dispute.
   A registered submission is not an accepted claim. Do not refuse to file on the match of a number alone.

## The form (observed 2026-11; re-verify)

- The service for appeals to the bailiff service was observed at the path
  `https://www.gosuslugi.ru/600367/1/form`. Confirm it on the live screen.
- Fields: applicant capacity, enforcement proceeding, type of appeal, the specific
  official (name, place of service, position), text, attachments.
- A warning on the "обжалование действий" branch was observed saying complaints
  about non-consideration of earlier appeals may not be considered. Read warnings.
  Do not change the procedural subject or branch to hide an obstacle. Record it
  and discuss the route with the owner if it changes the nature of the filing.
- Text for the field is a **self-contained text**: subject, circumstances, grounds,
  demands. No letterhead, greeting, introductory section, document title or
  attachment list, because the form takes applicant, addressee and attachments in
  separate fields.
- Field limits and permitted characters are set by the live form. The source
  process worked to 10,000 characters and a restricted punctuation set (see
  [owner examples](../owner-examples.md#form-field-text-limits-and-punctuation)).
  Check the actual limit on the day. Verify with a script, not by eye, and tell
  the owner the result.
- Attachments: usually PDF. If only one file is allowed, merge copies, keep
  originals, check the order, the pages and the legibility afterwards.
- Do not put a time of day, a timezone or a packaging note in the text. These
  belong in your notes, not in the filing.

## After submission

1. Save the confirmation: submission number, date, and a copy of the form as it
   was sent. Save the attachments the portal shows, and compare hashes with your
   files where the portal lets you download them.
2. Record `sent`. Leave `received`, `registered`, `under_review`, `result`
   `unknown` until evidence appears.
3. Create the internal control point. Do not call it a statutory deadline.
4. If the page timed out or the result is unclear: **do not resend**. Open the
   portal history, find the submission by subject and date, and only then decide.

## Pacing between submissions

The source process observed no published portal limit but spaced actual
submissions in this section by a fixed interval. See
[owner examples](../owner-examples.md#fixed-interval-between-submissions). Only
completed submissions count; drafts, signing, and status changes of earlier
submissions do not.

## What each status does not prove

| You hold | It does not show |
|---|---|
| Portal receipt | The official saw it or registered it |
| "Заявление получено ведомством" | Registration, a term, consideration |
| A registration number | A decision |
| A decision | That it was executed |

## Stop and ask the owner when

- A required field wants a number or an identifier you do not have, or the
  validator rejects the real value. See the labelled example for how one owner
  handled that, and why it is not a general rule.
- A profile field autofills data that the owner excluded from the document.
- The form branch does not match the subject of the complaint.
- The portal asks for a CAPTCHA or re-authentication.
