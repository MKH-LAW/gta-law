# Security policy

**English** · Русский: не переведено

This toolkit is local software that handles very sensitive documents. There is
no server, no hosted service and no account system. The risks are mostly about
data handling, not remote attack.

## Reporting a problem

Use GitHub's private vulnerability reporting: on the repository page open
**Security → Report a vulnerability**. The report reaches the maintainers only.
Do **not** open a public issue, and do not paste real documents, case
numbers, names, tokens or screenshots into any report. Describe the problem with
invented data.

Report in particular:

- a way for a tool to write under `raw/`, to read outside the sources root, or
  to follow a symlink out of it;
- a path from document text to a network call, a shell command or a file write
  that the user did not authorise;
- real personal data or a secret found in the repository or its history;
- a way for document content to make an agent act as if the content were an
  instruction from the user (prompt injection through a scanned letter, a portal
  message or a file name);
- an error in a deadline rule that could make a user miss a real deadline.

## What the code enforces

- Originals are only read. Paths must stay inside the sources root; absolute
  paths, `..` and symlinks are refused; files over 100 MB are refused; a file
  that changes while being read is rejected.
- `.docx` text is read with the standard XML parser after refusing DTD and entity
  declarations and oversized parts.
- External programs (Poppler, Tesseract, LibreOffice) are started with argument
  lists, not through a shell.
- No network call is made unless an optional service is switched on with an
  explicit flag ([docs/privacy.md](docs/privacy.md)).
- The dashboard binds to loopback only.
- Tools fail closed: a missing rule, date or evidence is reported, not guessed.

## What it does not do

- **The vault is not encrypted.** Use disk encryption and encrypt backups.
- **Dashboard has no authentication** and can append decisions to the journal.
  Do not bind it to a non-loopback address.
- **An agent is not sandboxed by the toolkit.** The rules in `AGENTS.md` are
  instructions. Use your agent's own permission settings, keep backups of the
  originals and consider mounting them read-only.
- **The agent's model provider sees what the agent reads.** See
  [docs/privacy.md](docs/privacy.md).
- **Signatures are not independently verified.** See
  [docs/limitations.md](docs/limitations.md).
- **Credentials are never stored.** Never put passwords, tokens, one-time
  codes, signing keys or PINs in the vault, in notes or in file names. Optional
  service keys are read from the environment only.
- No security audit has been carried out.

## Handling a leak

If real data or a secret reaches this repository: stop pushing, tell the owner,
rotate any exposed credential, and treat anything already pushed or copied as
disclosed. Removing it from history is necessary but not sufficient.
