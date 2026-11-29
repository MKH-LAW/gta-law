# Channel: Суд.РФ / ГАС «Правосудие»

**English** · [Русский](../../ru/playbooks/channels/sudrf-gas-pravosudie.md)

Electronic submission of procedural documents to courts of general jurisdiction
through the "подача документов" function of the court site (`sudrf.ru`) and its
personal cabinet, and monitoring of status on the same site.

**Status:** historical. Observed in use through 2026-11. The court portals change
often. Re-verify every screen.

## What was confirmed (historical)

- Signed PDF packages uploaded one document at a time through the cabinet.
- The portal reported a signature check ("Проверка ЭП пройдена") for each
  uploaded document.
- A submission number was issued and stored as the receipt.
- Later status checks through the site's lists and expanded histories.

**Not confirmed:** that a passed signature check means the court accepted the
document, registered it, or accepted the claim for proceedings.

## Preparation

1. **Right channel.** Procedural documents go through the court's electronic
   submission function, not through the court's ordinary "обращения граждан" form.
   At least one observed court site rejected procedural documents sent through its
   citizens'-appeals form. A court's own cabinet may be required.
2. **One subject per document and one document set per claim.** Separate claims
   get separate sets, separate attachments and their own motions. Do not merge
   subjects, and do not add late documents nobody asked for.
3. **A fee motion belongs with its financial documents.** If you attach bank
   documents for a fee motion, they are attachments to the motion, not to the
   claim. If the portal's upload area is shared, say so clearly in the names.
4. **Signed files.** A PDF made from the approved Word, signed in Госключ with the
   owner's signature, and, if the signature is detached, the matching `.sig` for
   each PDF. See [Госключ signing](gosklyuch-signing.md).
5. **Do not change documents after signing.** If something is wrong, go back to
   approval of the Word version.

## Filling the court's submission form

Check each against the live screen:

- Type of proceedings, the competent court, and the applicant's capacity.
- **Participants.** The form may require identifiers (birth date, address,
  identity details) that are not available for an official defendant. Do not
  invent them. If the form cannot be completed truthfully, stop, say exactly what
  is missing and what the signed claim says, and ask. If the portal accepts an
  incomplete card, tell the owner that the card and the signed claim differ.
  Do not substitute a body for a named official in the card just to pass the form.
- **Autofilled profile data.** Portals add profile data (place of birth, address,
  notification consents) to the case card on their own. Read the summary page
  before sending. If the owner told you not to transmit specific data and the
  portal adds it anyway, stop that submission and report. If the restriction
  applied to the document text only, say that the portal added profile data and
  never represent it as being in the document.
- **Notification address and consents.** Check them against the owner's
  instructions, not the portal's defaults.
- Upload each signed PDF, its related evidence, and the separate signed motion
  where one is needed. Check names, page counts and that the interface shows the
  signature on every uploaded file.

## After submission

1. Save the submission number and the confirmation. Hash what you can.
2. Open the submission's history and record each signature-check result per file.
3. Record `sent=confirmed`, `portal_signature_check=passed` (or as shown). Leave
   `received`, `registered`, `under_review` and `result` `unknown`.
4. Never resend because a status is slow. Verify the previous send first.
5. Set an internal control point. Court terms (for accepting a claim, for
   deciding a motion, for sending an act) are separate and statutory; do not mix
   them with the control date.

## Monitoring on the court site

- Read the lists, then expand the histories of the items that matter. Record the
  boundary of what you read.
- Download the primary PDF acts, hash them, read them. A list entry is not an act.
- A court card with no entries yet is not proof that nothing was filed. A
  discrepancy between the catalogue date and the PDF date is recorded as a
  discrepancy.
- Do not use a general portal status to override a substantive result written in
  the court's own act.

## Known pitfalls (historical)

| Pitfall | What to do |
|---|---|
| Document returned "as unsigned" although the signature check passed | The check and the court's acceptance are different things. Read the exact notice. Check that the form requires a particular signature type or attached `.sig`. Do not add a handwritten signature or change the agreed signing method on your own |
| Mixing the submission channel with a court's internal case-management system | They may be distinct systems with different operators. A body's statement about this is its position, not proof of where a specific notice came from |
| Autofill of personal data | See above |
| Rejection notice that names no specific defect | Check whether the notice states a defect and whether it can be fixed. Do not declare the rejection unlawful without the full picture |
| A site unreachable from your location | Do not change network settings or attempt workarounds. Record that this channel was not checked, with the date |

## Stop and ask the owner when

- The participants card cannot be filled in truthfully.
- The portal adds data the owner excluded.
- The signature indicator is missing on any uploaded document.
- A submission shows an unclear result.
