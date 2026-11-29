# Limitations

**English** · [Русский](ru/limitations.md)

What this toolkit does not do, what has not been verified, and where it is
likely to be wrong. Read this before you rely on it for a real filing.

## Legal

- **Not legal advice.** The toolkit organises paperwork and prepares drafts. It
  does not decide your position, your strategy or whether to file.
- **No lawyer has reviewed it.** The skills, playbooks, templates and deadline
  rules were written and checked by their author and by AI-assisted checks.
  Independent legal review is pending ([release-checklist.md](release-checklist.md)).
- **Norms go stale.** Statute references in the skills, playbooks, templates
  and the deadline rules carry a "last verified" date (2026-11-29) and a status.
  Re-check each one against the official text on the day you use it.
- **Some norms were checked only on secondary sources.** The consolidated
  texts of the Enforcement Law № 229-ФЗ, the КАС РФ, the ГПК РФ and the АПК РФ were
  checked on the public ConsultantPlus site, and some points on ГАРАНТ, not on an
  official consolidated source. Official portals publish original and amending
  acts, not consolidated codes. The latest amendments to the ГПК, the КАС and
  Закон РФ № 3132-1 could not be verified. Details:
  [skills.md](skills.md), "Legal currency", and
  [playbooks/legal-anchors.md](playbooks/legal-anchors.md).
- **Computed dates are internal controls.** A statutory period starts on its own
  trigger (for example competent receipt or registration) and needs its own
  evidence. The shipped default assumes no filing date (`confirmed_filing_only`);
  the opt-in policy `document_date_as_filing` treats the document date as the
  filing date for internal control only, labelled `presumed`. Registration of a
  filing and a forwarded copy do not reset it. Periods based on working days
  depend on the production calendar, which is built in for 2023 to 2027 only; a
  missing year (**2028 and later until you add it**) produces a visible "calendar
  not verified" error rather than a date.
- **Norm references in the deadline policy are marked `not_verified`** until you
  check them and set `verified_on` and `review_by`.

## Portals and channels

- **Portal steps are observations, not specifications.** Everything the
  playbooks say about Gosuslugi, the court sites, ГАС «Правосудие» and Госключ is a
  dated observation from 2026 (mostly October and November) of one person's
  workflow. Field limits, symbol rules, button names, throttling and
  re-authentication prompts change without notice. A screen that no longer
  matches is a reason to stop.
- **Owner-specific habits are examples.** Fixed intervals between submissions,
  form-validator workarounds, a presumed filing date and text restrictions came
  from one person's circumstances ([playbooks/owner-examples.md](playbooks/owner-examples.md)).
- **No portal client and no browser automation are shipped.** The two portal
  skills describe how an agent may work with a person present, in the person's
  own logged-in session. They have not been run against a live portal in the
  version published here.
- **Not all channels are covered.** Complaints to judicial qualification
  collegiums (ККС), requests to the Judicial Department, acceleration
  applications, paper filing and any portal not listed are outside the playbooks.

## Signatures

- **Independent verification of УКЭП is not implemented.** The process records
  a hash match, the presence of a `.sig` file and what the portal reported, as
  three separate facts. None of them proves the signature is valid. Record the
  independent check as `not_performed` unless you ran one
  ([playbooks/channels/gosklyuch-signing.md](playbooks/channels/gosklyuch-signing.md)).
- The agent never signs and never has access to your key, PIN or confirmation
  codes.

## Extraction, OCR and classification

- **No measured accuracy.** OCR quality and document classification have not
  been measured on a labelled sample. The OCR acceptance gate (at least 100
  characters, mean word confidence of at least 50 per page) is a technical
  filter, not validation: names, dates, numbers and amounts can be wrong at any
  confidence, and handwriting is not reliable.
- The TypeSafe classifier's thresholds (0.85 and 0.90) are untested defaults;
  its best outcome is `candidate_for_human_review`.
- A clean `ok` extraction can still be the wrong document. Nothing checks
  meaning.
- `.docx` headers, footers and embedded images are not read (a warning is
  recorded). MarkItDown has been reported to crash on some Word files; the
  built-in reader then takes over.
- OCR text is not searchable locally until a person has reviewed it.
  `source_search` reads only `wiki/extracted-sources/` and the registry cards;
  accepted OCR text sits in the queue until it is fed to Hindsight or saved with
  `python3 -m extraction.ocr_export`, whose `--reviewed-by` is an attestation the
  tool cannot verify ([extraction.md](extraction.md)).
- Search is keyword and identifier based, not semantic. "Nothing found" does not
  mean "does not exist".
- The stricter design in [extraction-adr-001.md](extraction-adr-001.md), which
  would control legal assertions from source to answer, is a **proposal**. It is
  not implemented.

## Optional services

- **Hindsight is non-canonical.** It is a retrieval projection of the queue; the
  vault stays authoritative. A guard from the original deployment that checked
  the server's model-provider route is not included. See
  [optional-services.md](optional-services.md).
- **Graphify is non-canonical.** Its graph (a similarity or reference found by a
  parser or a model) is not a procedural relation, a chain or a deadline source,
  and its inferred edges change between runs. Run on prose, it sends the text to
  your assistant's model provider ([recipes/graphify](../recipes/graphify/README.md)).
  What each recipe sends out, and what it does not guarantee, is in
  [optional-services.md](optional-services.md).
- Any other external retrieval or graph service you attach is likewise a derived
  view, not evidence. Treat its output as a candidate until you have opened the
  source.

## The agent

- **Agents misread, mislabel and sometimes ignore rules.** The method makes
  uncertainty visible (`needs_review`, audit indexes, rejected relations) but
  does not remove it. How reliably a given agent and model follow `AGENTS.md`
  has not been measured.
- The scenario tests of the skills are **dry runs by reading** against
  fictional inputs. No agent session has been run against a live portal or a
  live court, and Codex or Claude Code skill loading has been checked only to
  the extent of the file format ([skills.md](skills.md)).
- A rule is not a barrier. "Never write under `raw/`" is an instruction to the
  agent; the code of the tools and the extraction enforce it for themselves, but
  an agent with shell access could still break it. Keep backups.

## Platform and scale

- Python 3.11 or newer. Extraction is POSIX only (it uses `fcntl` locks); macOS
  and Linux have been used, Windows has not been tried.
- One user, one machine. No multi-user support and no authentication on the
  dashboard.
- Behaviour on very large vaults has not been tested.
- The interface of the dashboard is in Russian.

## Documentation

- Documentation is English first with a Russian translation. Each translation
  names the English file and commit it was translated from; if they differ, the
  English file wins.
- Four general-purpose helper skills used by the original workflow are not
  shipped ([skills/THIRD_PARTY.md](../skills/THIRD_PARTY.md)).

## Data

- The repository contains no real case data. The demo vault is fictional and
  generated. The privacy scanner is heuristic; see [privacy.md](privacy.md).
