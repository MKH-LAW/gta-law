# Privacy and the data boundary

**English** · [Русский](ru/privacy.md)

Legal paperwork is full of personal data: names, addresses, case and proceeding
numbers, payment details, health and family facts. This page says what the
toolkit does with it, what leaves your machine and under what condition, and
what you must keep out of the repository.

## What the toolkit does by default

- It runs on one machine. The tools in `tools/` and the extraction package
  read local files and write local files.
- It makes **no network calls by default.** The extraction package has a test
  that checks this (`tests/extraction/test_extraction_no_network.py`). MarkItDown
  is run in a subprocess on local paths, without plugins, a language model or a
  cloud endpoint.
- The dashboard binds to `127.0.0.1` and loads no external assets. It has no
  authentication, so do not expose it beyond loopback.
- It installs no daemon, timer, telemetry or update check.
- It stores no credentials. Keys for optional services are read from the
  environment only and are never printed or written.

## The AI agent is outside the toolkit

This is the most important point. You run the toolkit with a coding agent
(Claude Code, Codex or similar). **When the agent reads a file, the content of
that file is sent to the agent's model provider** under that provider's terms.
That includes originals, extracted text, snapshots and registries. The toolkit
cannot prevent this and does not control it.

What follows for you:

- Decide, before the first ingest, whether you accept that your provider sees
  the documents you let the agent read. Read the provider's data-retention and
  training terms for your plan.
- Keep out of the agent's reach anything that is not needed: other people's
  documents, passwords, tokens, one-time codes, signing keys.
- A calendar connector, mail connector or browser tool attached to the agent
  is a further route out. The rules in `AGENTS.md` forbid external actions
  without your explicit authorisation, but a rule is not a technical barrier.
- If you cannot accept this, do not use a hosted agent on real documents. The
  tools, the vault format and the extraction can be used by hand; an agent that
  runs wholly on your own hardware has not been tried with this toolkit.

## Optional services: what leaves the machine

Both are off by default and do nothing unless you pass the named flag.

| Service | Enabled by | What is sent | Where |
|---|---|---|---|
| Hindsight (retrieval projection of the queue) | `--allow-network` and `GTA_HINDSIGHT_URL` | The text of queued records, in batches; search queries | A server you operate; that server's own language-model provider then sees the text |
| TypeSafe classifier (suggests a document kind) | `--allow-external-document-text` and `TYPESAFE_API_KEY` | The extracted text of one document | The hosted TypeSafe API |

The original deployment had a guard that refused to feed Hindsight when the
server was not on an approved provider route. That guard depended on one
container set-up and is not included. Check which provider your Hindsight
server uses before you feed it. See [optional-services.md](optional-services.md)
and [extraction.md](extraction.md).

## What is private

Everything derived from real documents is private, not only the originals:
extracted text, OCR output, snapshots, registries, search indexes, SQLite and
Parquet files, queue databases, OCR page images, reports, logs, receipts and
screenshots. Hashes, file names and offsets can reveal which document you hold.
Names of people and bodies in a calendar title are also a leak.

Rules:

1. Keep the vault, the sources folder and the extraction working area **outside
   this repository** and on storage you control. The default working area is
   inside the vault, which is private; it must never be committed.
2. Encrypt the disk and your backups. The vault is plain text and is not
   encrypted by the toolkit.
3. Never put real data in an issue, a test, a skill, a template or a commit
   message. The repository holds only the method, the tools, the templates and a
   fictional demo.
4. Do not put sensitive source text in a calendar title (`AGENTS.md`, absolute
   rule 7).

## Keeping real data out of this repository

- The `.gitignore` excludes local vaults, SQLite files and environment files.
  That is a convenience, not a control.
- Run the privacy scanner before every commit:

  ```bash
  python3 scripts/privacy/scan_repo.py --root .
  ```

  It scans the working tree and the full Git history for home-directory paths,
  e-mail addresses, private IP addresses, key and token shapes, and phone, INN,
  SNILS and passport-like numbers. Pass `--denylist <file>` with your own list of
  forbidden terms (names, numbers, places), kept **outside** the repository. It
  exits with status 1 when it finds anything. Files that are not text (PDF, Word,
  images) are findings unless you have read them by hand and listed their path
  and SHA-256 in `scripts/privacy/reviewed-binaries.txt`; a file that changes
  after review is reported again. `scripts/check.sh` runs the whole check.
- The scanner is heuristic. It will not catch a name it does not know. A
  deny-list is only as good as its list, and a human review is still needed
  before the repository goes public ([release-checklist.md](release-checklist.md)).
- Work in a feature branch. If real data is committed by mistake, treat the
  repository as compromised: rewriting history is not enough once it has been
  pushed anywhere.

## Sharing and publishing

Use only the fictional demo for screenshots, bug reports and examples. Do not
publish a vault, a derived database or a backup. If you contribute back, follow
[CONTRIBUTING.md](../CONTRIBUTING.md).

## What is not covered

- No privacy impact assessment or legal review of data-protection obligations
  (for example under Russian personal-data law) has been done. If you process
  other people's data, that is your responsibility.
- No threat model for a multi-user machine. The toolkit assumes a single user on
  a single trusted machine.
