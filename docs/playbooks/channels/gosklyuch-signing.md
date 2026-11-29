# Signing in Госключ: hash, `.sig`, portal check, independent verification

**English** · [Русский](../../ru/playbooks/channels/gosklyuch-signing.md)

How an enhanced qualified electronic signature (УКЭП) was applied to approved PDFs
through the Госуслуги signing flow and the Госключ app, and how to record what
came back.

**Status:** historical. Observed in use through 2026-11.

## The one rule

**The owner signs, personally, on their own device, in their own Госключ.** An
agent never signs and never has access to the signing key, PIN or confirmation
codes. A request sent for signing is not a signature. Everything below is about
preparing for that act and checking its output.

## Four different things

| Thing | What it tells you | What it does **not** tell you |
|---|---|---|
| **SHA-256 match** between the returned PDF and your approved PDF | The two files have identical bytes. Nothing changed in transit | That the signature is valid, or who made it |
| **A `.sig` file** | A detached signature object exists and has been paired with a PDF | That it is valid, that it covers this exact PDF, or that the certificate was trusted |
| **Portal signature check** (for example "Проверка ЭП пройдена" on a court site, or "подписано УКЭП" on Госуслуги) | What that portal reported at that time | That the file will be accepted, that the court registered it, or that an independent check would agree |
| **Independent cryptographic verification** | Certificate chain, revocation status and trusted time were checked by a tool you control | Anything beyond the signature, for example acceptance of the filing |

The ported process implemented the first three. It did **not** implement the
fourth. Record the independent verification as `not_performed` unless you ran
one and kept the tool, date and output. Never say a signature is valid on the
strength of a hash match, a `.sig` file or a portal message.

## Preparing the package

1. Gate 2 passed: the exact Word version is approved.
2. Export each PDF from the approved Word. Check text, pages and layout against
   the Word.
3. Name files so you can pair them later. Keep a short, stable name per document.
   Keep the approved PDF in a folder separate from the one that receives the
   returned files.
4. Compute SHA-256 for each approved PDF and write it in the record.
5. Decide the package shape. The source process sent separate packages per claim
   or per matter and limited each package to what the service accepted at once.
   Check the service's current limits.
6. Choose the signature type the destination requires (УКЭП, and attached or
   detached). Do not guess; read the destination's requirements. If the
   destination may require detached `.sig` files, ask the service to return them.

## What happens (observed 2026-10, 2026-11)

1. The owner uploads the PDFs to the Госуслуги signing service as a package. (An
   agent may prepare the package and stop; the owner confirms.) The portal tells
   the owner the signing window.
2. The service sends a request to the owner's Госключ app.
3. **The owner signs in Госключ.**
4. The portal shows the package as signed, with the date.
5. The owner or the agent downloads the signed PDFs and the signature files. A
   service may deliver a ZIP. Extract it in a temporary location and keep the
   archive as received. Present individual files, not an archive, to the owner.

## Verifying what came back

For every document in the package:

1. **Status.** Check the status of each package, not just the overall one.
   Record the date and the signing service's reference number.
2. **Hash.** SHA-256 of the returned PDF equals the approved PDF. If not, stop.
   Do not file. Find out why.
3. **Pairing.** Each `.sig` has a matching PDF, one to one. Store them side by
   side under matching names.
4. **Evidence.** Save screenshots or PDFs of the confirmation. Save the signed
   files unchanged.
5. **Record.** In the filing record: `signed`, `portal_signature_check`
   (as reported by the signing portal), `independent_signature_verification`.

Hash commands:

```bash
shasum -a 256 approved.pdf returned.pdf      # macOS
sha256sum approved.pdf returned.pdf          # Linux
```

## If you want an independent check

Independent verification means a tool that validates the certificate chain to a
trusted accredited certification centre, checks revocation, and checks time. Use
tooling of your own choice for Russian УКЭП (for example a CryptoPro-based tool),
or a verification service that is not the portal that received the filing. Record
the tool and its version, the date, the exact input files and the output.
Note that a second portal's verifier is still a portal check; it is only more
independent than the one that received your filing. This repository does not ship
a verifier.

## What not to do

- Do not change a PDF after signing. A changed byte invalidates the signature and
  breaks the hash match.
- Do not add a handwritten signature or alter the agreed signing method without the
  owner's instruction.
- Do not treat "sent for signing" as "signed", or "signed" as "sent".
- Do not claim that a passed court-site check means the court accepted the filing.

## Signature block in the document

For a document that goes with a УКЭП, the source template ends with the full name
and the date, with no lines or fields for a handwritten signature. Whether the
destination requires anything else is a question for the destination's current
rules. The date written in the document is not evidence of signing or filing.

## Simple electronic signature protocols

Some forms (for example certain citizens'-appeal forms) use a simple electronic
signature based on the state identity system (ЕСИА) and issue a protocol file.
Keep those protocols as technical evidence of the submission. They show what that
form recorded; they are not УКЭП verification.
