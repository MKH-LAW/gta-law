# Channel matrix

**English** · [Русский](../ru/playbooks/channel-matrix.md)

One table across channels. Every row is a **historical** observation from the
process this repository was ported from, with the month of the last observation.
None is a guarantee. Before use, re-verify the screen, the field limits and the
norms on the day you act.

**Re-check portal screens, field limits and requirements on the live portal before every filing.** The months below are historical observations, not current facts.

## Reading the columns

- **Confirmed actions**: things the owner's records showed to have happened through
  this channel.
- **Manual steps**: human acts. The agent prepares and waits.
- **Confirmations to keep**: what to save and hash after the step.
- **Does not prove**: the common over-reading of that confirmation.
- **Last observed (historical)**: month when the behaviour was last seen. Older
  than a few months, treat as a hint.

## Matrix

| Channel | Confirmed actions | Manual steps | Confirmations to keep | Does not prove | Last observed (historical) |
|---|---|---|---|---|---|
| **ФССП via Госуслуги** ([playbook](channels/fssp-gosuslugi.md)) | Prepare text and attachments after theses approved; submit; check receipt and status; spaced submissions | Log in; fill the form; press send; resolve CAPTCHA or re-authentication | Submission number and date; copy of the form as sent; attachment list; status text | Registration, consideration, execution; a working API client for any account | 2026-11 |
| **Прокуратура via Госуслуги** ([playbook](channels/prosecutor-gosuslugi.md)) | Submit an appeal after theses approved; portal card showed "Заявление получено ведомством" once | Log in; fill the form; press send | Portal card or form copy as PDF with SHA-256; submission number | Registration by the prosecutor; a check; a decision | 2026-11 |
| **Суд.РФ / ГАС «Правосудие»** ([playbook](channels/sudrf-gas-pravosudie.md)) | Upload signed PDFs one set at a time; per-file signature check shown; later status and history reads | Log in; fill the submission form and participants card; accept the agreement text if the site asks and the owner agrees; press send | Submission number; per-file "Проверка ЭП пройдена"; final summary page; downloaded acts with hashes | Acceptance of the claim, registration, or a decision | 2026-11 |
| **Remote access to case materials** ([playbook](channels/remote-access-to-case-materials.md)) | Petition per case prepared, signed, sent; statuses checked | As above for the court portal; check access in the court's cabinet | Submission number; signature check; any court notice | That access was granted, or that the petition was decided | 2026-11 |
| **Complaint to a court chair** (organisational) | Prepared, signed, sent through the court's submission function or its citizens'-appeal form where that form accepts the subject; receipts saved | Same as the court portal. For a citizens'-appeal form: agree to the simple-signature protocol | Receipt; ЕСИА protocol file where issued; the portal-held copy of attachments, hashed | Registration; that the chair examined it; that a forwarded copy was received | 2026-10 to 2026-11 |
| **Госключ signing** ([playbook](channels/gosklyuch-signing.md)) | Owner signed PDF packages; returned PDFs and `.sig` files matched the sent PDFs by SHA-256; service reported "подписано УКЭП" | Owner uploads or confirms the package, signs in the app | Signed PDFs, `.sig` files, service reference numbers, confirmation screenshots | A valid signature (not independently verified); that anything was sent | 2026-11 |
| **Court site status reads (`sudrf.ru`)** | Lists and expanded histories read; primary PDF acts downloaded, hashed, read | Log in where needed | Item-by-item register with source and date of each observation | A complete picture: list views omit detail | 2026-10, 2026-11 |
| **Госуслуги notifications and documents** (collection only) | Collecting notifications and attachments per application with checkpoint | Log in; say which notice types to include | Per-application folder; file hashes; checkpoint file | Completeness unless the whole requested range was reconciled | 2026-11 |
| **Calendar reminders** | Some reminders were created in some environments | Tool access and approval | The event ID the calendar tool returned | That a control is a statutory deadline; that reminders were synced for all controls | Partial; historical only |

## How to use this table

1. Pick the row, then open its playbook.
2. Compare the **Manual steps** to what you are about to ask an agent to do. If the
   agent would take a manual step, stop and take it yourself.
3. Before you act, check the live portal against the "Confirmations to keep"
   column. If the screens or numbers differ, treat the matrix as out of date and
   update it in your own copy with the date.
4. Add your own row for any channel you use that is not here. Keep the
   "last observed" column honest.

## What the matrix does not cover

- ККС (judicial qualification collegiums), the Judicial Department, and other
  organisational channels. They existed in the source process but are not
  playbooked here; their template is a candidate for later.
- Paper and in-person filing, post, bailiff service on paper.
- Any portal not listed.
