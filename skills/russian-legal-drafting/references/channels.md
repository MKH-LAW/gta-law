# Filing channels: constraints that shape the text

Channels change. Every limit, symbol list and field name below is a **recorded local profile** from the
workflow this skill was extracted from. Confirm each on the live form and official instructions before
relying on it, and note the date. Never silently truncate relief, distort a quotation or delete meaningful
identifier characters to fit a form.

## ЕПГУ / Госуслуги text fields (e.g. a complaint to ФССП typed into the form)

- Check the limit of the specific field in the current form. Use the user's stated cap (profile
  `portal_text_profile.max_chars`, example 10 000) or the live field's smaller limit, whichever is lower.
- Prepare a **self-contained** text for the field: subject, circumstances, grounds, requests straight away.
  No header, greeting, introduction, document title or list/page count of attachments. The applicant's data
  and the addressee are entered in form fields; attachments are uploaded separately.
- Punctuation profile (example, from one service): only period, comma, colon, hyphen, dash, slash; no «№»,
  quotation marks, brackets or semicolons. Check length and symbol whitelist with
  `scripts/check_portal_text.py` and report the result (count and offending symbols) to the user. Count
  spaces and line breaks the way the form does; distinguish characters from bytes; inspect hidden Unicode;
  keep a legally faithful original separately from the portal adaptation.
- Brackets in verbatim quotations of norms are replaced by dashes without changing words or meaning. A norm text
  changed in meaning is not presented as a direct quote. Explanations of the adaptation go to the user or a
  working note, never into the complaint.
- Where the form does not accept the real number of a contested decision, see the validator rule in
  `gosuslugi-fssp-submissions` (opt-in only). The real number is always stated in full in the legal text.

## ГАС «Правосудие» and court e-filing

- A document can be returned as "unsigned" even when the signature check passed. Check the form's current
  requirements and the agreed signing method. Do not add a handwritten signature and do not change the agreed
  signing method without the user's instruction.
- Distinguish: uploaded, sent to the signing service, personally signed, sent to the court system, signature
  check, arrived at court, accepted for proceedings. A successful signature check does not show acceptance of
  the claim. Do not resend a claim only because a status is slow; verify the result of the earlier submission
  first.
- Electronic-filing orders of the Judicial Department were replaced in July 2026 (general-jurisdiction courts:
  order № 222 of 29.07.2026 replacing № 251; justices of the peace: № 221 replacing № 168). Instructions that cite
  the old numbers are stale; check the court's current instruction.
- Procedural documents go through the court's procedural-filing channel (personal cabinet / document-filing
  section), not through a general citizens' appeals form, which may reject them. This was observed at one large
  city court in 2026; verify on the court's official site for the court you address.

## Separate claims via a signing service and ГАС (workflow extracted from practice)

- Prepare each claim and its fee motion (ходатайство о госпошлине) as a separate bundle; check that financial
  documents belong to the motion; do not add late documents the user did not approve; do not rework documents
  after signature.
- Approval of the specific final Word allows the matching PDF. If signing and filing were separately commissioned,
  continue after the **user personally signs**. Compare the PDF with the approved Word (pages, legibility,
  attachments). A material change after approval is not disguised as technical conversion.
- In a signing service (e.g. Госключ), the user signs personally. Do not treat "sent for signature" as signed.
  Download signed documents and signature files in the form the service returns; match each detached `.sig` to
  its file; compare returned documents with the approved ones; unpack technical archives in a temporary place
  and give the user separate files, not an archive. Check that the court interface shows a signature on each
  uploaded document.
- If the service reports simultaneous editing of an application, stop, restore the current state and compare the
  contents before continuing. Do not assume the certificate: establish it from sufficient data; ask the user if
  materially unclear.
- In the court's form choose the type of proceedings, the proper court and the applicant; per claim upload the
  signed PDF, its evidence and an independently signed fee motion. Check signatures, titles, page counts,
  participants and the address for court notices. Do not invent identifiers, birth dates or addresses of
  individuals. Do not substitute a state body for an official named as administrative defendant; if the card
  requires unknown data, establish whether filing with the defendant as stated in the signed claim is allowed.
  If the card is mandatory or admissibility is unknown, do not send an incomplete package: report the obstacle.
  If it is allowed, tell the user the difference between the card and the claim.
- Before sending, check data the portal inserts automatically on the overview screen (for example place of
  birth). If the user forbade particular data in portal fields as well and it cannot be removed, stop that
  submission and explain the exact obstacle. Check separately the authority to give consents to notifications
  and the correspondence address.
- After sending: save the registration number, confirmation and composition; check the status in the history.
  Where project rules require it, immediately create and verify control records and calendar events; never present
  unconfirmed control as created.
