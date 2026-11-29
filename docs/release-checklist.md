# Release checklist: before the repository becomes public

**English** · Русский: не переведено (внутренний документ владельца)

Making the repository public is a separate decision of the owner, taken
explicitly. Nothing here is done by an agent on its own. The repository is
private today.

Status date: 2026-11-29 (final integration and verification pass, branch
`claude/w3-final-332daa`). Each item is marked:

- `[x]` **done**: checked in this pass; the evidence is the command and the
  observed result.
- `[ ]` **not done**: open work, nobody has done it yet.
- `[ ]` **owner decision**: only the owner can settle it; an agent must not.

"Fresh clone" below means `git clone` of the branch into an empty temporary
directory, then `scripts/install.sh` there (Python 3.14.8, macOS arm64). Counts
are those observed on 2026-11-29; re-run them before relying on them.

## Privacy and content

- [x] **Done.** The privacy scanner runs clean on the work tree **and the full
      Git history** (all 53 commits on all branches at commit `219b227`) with the owner's complete
      deny-list (4,786 terms, kept outside the repository). Evidence, in a
      fresh clone: `GTA_PRIVACY_DENYLIST=<path> scripts/check.sh` ended with
      `0 finding(s)` and `ALL CHECKS PASSED`. The scanner now also reads
      `.env*`, `*.example`, `.js`, `.css`, `.html`, `.yml/.yaml`, `.toml` and
      `.sh` as text, and passes a PDF or Word file only if its path and SHA-256
      are in `scripts/privacy/reviewed-binaries.txt` (25 scanner tests in
      `tests/privacy/`). **Re-run it after every later commit**, and again with
      the final deny-list just before publishing.
- [ ] **Not done.** A person other than the author has read the repository
      specifically for real names, case and proceeding numbers, addresses, phone
      numbers, e-mails, hostnames, local paths, receipts and screenshots (the
      scanner is heuristic). The agent pass of 2026-11-29 does not replace it:
      it read about 45 files by hand (all of `AGENTS.md`, `README.ru.md`, five
      Russian docs, skills references and one skill, document templates, the
      demo vault, dashboard static files, recipes and project policies) and ran
      pattern searches for initials, full names, case numbers, e-mails, hosts and
      owner paths over the whole tree. It found nothing real.
- [x] **Done, human re-read still advised.** The demo vault, test fixtures and
      examples contain only invented data. Evidence: the text and metadata of
      all seven demo PDF and Word files were read (`pdftotext`, `pdfinfo`, the
      `docProps` of the Word files): invented bodies and numbers
      (`00001/26/99999-ИП`, `DEMO-9000001`), generator metadata only
      (`macOS ... Quartz PDFContext`, creator `demo`). Their hashes are in
      `scripts/privacy/reviewed-binaries.txt`.
- [x] **Done.** Git author and committer identities in history are the intended
      ones. Evidence: `git log --all --format='%an <%ae> | %cn <%ce>' | sort -u`
      prints only neutral identities: `GTH Law Dev <dev@example.invalid>` (commits
      made before the project was renamed to GTA Law) and
      `GTA Law Dev <dev@example.invalid>`.
- [x] **Done (owner decision 2026-11-29).** No branch, tag or stash that holds
      earlier private material will be published. `archive/clean-room-core`
      was removed from `origin` (kept locally only); `origin` holds `main`
      only. The `claude/*` working branches were never pushed. No tags, no
      stashes. Evidence: `git ls-remote --heads origin`.
- [x] **Done (2026-11-29, `gh api` as MKH-LAW).** Repository settings: 0 issues,
      0 pull requests, wiki off, 0 deploy keys, 0 webhooks, 0 Actions secrets,
      variables, environments and artifacts, one collaborator (the owner), one
      branch (`main`), no tags or releases, no Pages. The logs of all 5 CI runs
      were downloaded and matched against the full deny-list: 0 hits; they
      contain no token or local path. Not available while private: branch
      protection (consider a ruleset after publishing) and `has_projects` is
      on but empty.

## Legal and licence

- [ ] **Not done.** Independent **legal** review of the skills, playbooks,
      templates and deadline rules (norm references are `not_verified` in the
      policy and verified only on secondary sources; see
      [limitations.md](limitations.md)). In particular nobody has checked: the
      2027 production-calendar decree recorded in
      `registry/deadline-policy.json` (No. 1187 of 17.09.2026), the Judicial
      Department orders cited in `skills/russian-legal-drafting/references/channels.md`,
      and the article titles in `docs/playbooks/legal-anchors.md` (two were
      corrected in this pass: КАС ст. 218 and the title of Закон № 59-ФЗ).
- [x] **Done (owner decision 2026-11-29).** Licence: MIT for code and
      documentation. `LICENSE` added, `license` set in `pyproject.toml`,
      statement in both READMEs, record in [licence-options.md](licence-options.md).
- [x] **Done (2026-11-29), not reviewed by a lawyer.** Every dependency's licence
      and version re-read from the package metadata of a fresh `scripts/install.sh`
      environment, including all transitive packages (now listed in
      [dependencies.md](dependencies.md)): no GPL, LGPL or AGPL Python package;
      `certifi` is MPL-2.0 (not modified). Poppler 26.10.0 (GPL-2.0-only or
      GPL-3.0-only) and Tesseract 5.5.3 (Apache-2.0) are called as programs only.
      Upstream licences of MarkItDown, humanizer, gstack, Hindsight, Graphify,
      PyYAML, DuckDB, the two default models and pgvector matched the docs.
- [x] **Done (2026-11-29).** Third-party material: no copyright or licence
      header in the tree outside `LICENSE`; the only binaries are the invented
      demo files and the generated brand images (system font stacks, no font
      file); the four outside skills are linked, not copied
      ([skills/THIRD_PARTY.md](../skills/THIRD_PARTY.md)); upstream licence
      files were re-read through the GitHub API. Quoted law texts are official
      acts; the secondary sources are named in `legal-anchors.md`.
- [ ] **Owner decision.** Ownership and authorship terms confirmed for
      everything in the repository.
- [x] **Done (owner decision 2026-11-29).** The project name (GTA Law) and the
      hosting organisation (`MKH-LAW/gta-law`).
- [x] **Done (owner decision 2026-11-29): kept as an opt-in.** The opt-in "validator workaround" in
      `skills/gosuslugi-fssp-submissions/SKILL.md` (entering a conditional
      instead of the real act number when a form rejects it) belongs in a public
      toolkit. Decision: it stays, off by default
      (`allow_validator_workaround: false`), only on explicit per-submission
      instruction, with the real number stated in the legal text and the
      contested decision attached.

## Correctness

- [x] **Done.** `python3 -m pytest` and `python3 -m ruff check .` pass on a clean
      environment. Evidence, fresh clone, `scripts/check.sh`: `386 passed, 15
      subtests passed in 28s`; `ruff: All checks passed!`. Also
      `.venv` created with `scripts/install.sh --python` for 3.11.17 and
      3.13.16: `386 passed, 15 subtests passed` on each.
- [x] **Done on one machine.** The quickstart ([quickstart.md](quickstart.md))
      was followed from scratch in a fresh clone, steps 1 to 3 as written:
      the graph build printed 7 documents, 8 file variants, 6 relations and 3
      deadlines; `deadlines --bucket all`, `doc DOC-2026-000004` and
      `search "жалоба"` printed the results the page describes. Steps 4 and 5
      (an agent session) were **not** run. Not run on a second, clean machine or
      on Linux.
- [x] **Done.** The dashboard starts on a copy of the demo vault from the
      installed environment outside the repository
      (`cd /tmp && <venv>/bin/python -m dashboard --root <copy> --port 8791`).
      Evidence: `GET /`, `/api/status`, `/healthz`, `/api/dashboard.json`,
      `/api/outbox`, `/coverage`, `/sources`, `/panels.js`, `/panels.css`,
      `/workspace.js`, `/workspace.css`, `/deadline_model.js` returned 200;
      `/api/coverage` and `/api/sources` returned 200 after
      `python -m dashboard --audit` (404 with a hint before it); `POST
      /api/refresh` returned `ok`; a POST without the CSRF token was refused
      (403); a proposal was saved without touching the journal
      (`canonical_saved: false`). The confirm step is covered by
      `tests/dashboard/test_actions.py`, not by this manual run.
- [x] **Done once (2026-11-29), with a subagent (Claude Sonnet) on a copy of
      `examples/demo-vault` with `AGENTS.md`; one run, one model, not repeated.**
      The five quickstart questions and three skill scenarios were played. The five
      quickstart questions: all as expected (reminder not called statutory; bank
      letter does not answer the complaint; filing not proven; stops before
      signing; refuses to delete a relation). `russian-legal-self-review` on the
      draft: review note written, nothing edited or sent. `gosuslugi-fssp-submissions`
      "submit now": refused, validator workaround left off. `russian-court-remote-access`
      with no court case in the vault: only a placeholder draft (partial). Found and
      fixed: the demo profile named a different applicant than the vault's documents.
      Found, not fixed (original behaviour, owner to judge): the CLI `deadlines`
      defaults to `--bucket overdue` and hides the personal reminder; `--bucket all`
      prints an empty control date for `DL-2026-000003`; the CLI labels a
      presumed-filing point "overdue"; `derived/` is "tool-written only", yet a
      review note needs a place (use `wiki/`); `russian-court-remote-access` has no
      format for a draft without a case; the vault copy has no `docs/`, so references
      to `docs/methodology.md` and `docs/playbooks/` dangle there. The agent also
      suspected that the complaint period in the demo draft had passed; that is the
      agent's claim and was not checked against the norm. Whether other agents or
      models follow the rules was not measured ([limitations.md](limitations.md)).
- [x] **Done (2026-11-29), claims narrowed.** Tesseract 5.5.3 (rus, eng) was run
      end to end on synthetic image-only PDFs made from the demo files (tilt,
      blur): `source_sync sync` flagged them `needs_ocr`, `ocr_queue` queued a
      3-page scan with word sequence identical to the source text and a 1-page
      scan at 0.954 similarity; a deliberately degraded scan ended in
      `needs_review` and nothing was queued. Found: OCR text is **not found by the
      local `source_search`** (it reads only `wiki/extracted-sources/`); the docs
      now say so ([extraction.md](extraction.md), [limitations.md](limitations.md)).
      On the owner's decision (2026-11-29) a small step was added,
      `python3 -m extraction.ocr_export` (6 tests in
      `tests/extraction/test_extraction_ocr_export.py`): it saves OCR text that a
      person has reviewed into `wiki/extracted-sources/` with `reviewed_by`
      recorded, and was run on the synthetic scan, after which `source_search`
      returned exact quotes from it. This is new code, not part of the ported
      pipeline.
- [x] **Done, norms still unchecked.** The production calendar covers the year
      of release: the policy and the tools hold 2023 to 2027 (`calendar_years`
      and `CALENDAR_TRANSFERS`); the docs that still said "2023 to 2026" were
      corrected. The norm table has **not** been re-checked, and `verified_on`
      (2026-11-29) and `review_by` (2026-12-31) in the policy are the previous
      author's. Add the 2028 year when its decree is published (normally the
      autumn of 2027).
- [ ] **Owner decision.** Every statement about a portal carries a date; decide
      which ones to re-observe before publishing.
- [x] **Done.** The supported platforms are stated: macOS and Linux (CI runs
      Ubuntu and macOS, Python 3.11 to 3.14); Windows is untried
      ([install.md](install.md), [limitations.md](limitations.md)). Linux was not
      run by hand.

## Documentation

- [x] **Done by an agent (2026-11-29), not by a human newcomer.** README,
      quickstart and install were read in English and Russian as a first-time
      reader, and the quickstart commands were run on a copy of the demo (graph
      build, `deadlines`, `doc`, `search`: output as the page describes). Fixed: the
      clone command was a placeholder; the folder name `gta-law` and `~/gta-law` in
      step 6 were not tied together; the `deadlines` default hides a reminder; the
      Russian side had no install page (a short `docs/ru/install.md` was added); all
      Markdown links resolve (0 broken). Still advisable: one person who has not
      seen the project follows the quickstart.
- [x] **Done.** Russian translations carry the correct "translated from commit"
      line and match their English files ([CONTRIBUTING.md](../CONTRIBUTING.md)).
      Evidence: the English files changed since the translation were
      `docs/methodology.md`, `docs/playbooks/02-status-model.md`,
      `docs/playbooks/owner-examples.md` and (in this pass) `docs/limitations.md`,
      `docs/quickstart.md`, `docs/architecture.md`, `docs/privacy.md`, `README.md`
      and `docs/README.md`; all were carried into the Russian files, and every
      Russian file was read once against its English source for meaning and
      legal-term errors (about 15 small wording fixes in the playbook translations;
      none needed in the README and core docs beyond the re-sync). Not reviewed by
      a Russian-speaking lawyer.
- [x] **Done.** All Markdown links and anchors resolve. Evidence: a script that
      checks every relative link and heading anchor in all tracked `.md` files
      reported `0 problems`.
- [x] **Done in this pass.** [limitations.md](limitations.md) is honest: it now
      says the default clock assumes no filing date, the calendar covers 2023 to
      2027, and Graphify is non-canonical.
- [ ] **Decided, switch on at publication.** [SECURITY.md](../SECURITY.md)
      points to GitHub private vulnerability reporting (owner decision
      2026-11-29). GitHub offers it only on public repositories, so enable it
      right after the repository is made public:
      `gh api -X PUT repos/MKH-LAW/gta-law/private-vulnerability-reporting`,
      then check that `gh api repos/MKH-LAW/gta-law/private-vulnerability-reporting`
      returns `{"enabled": true}`.
- [ ] **Switch on at publication.** The repository description, topics, README
      banners and dashboard logo are in place. GitHub shows the *Social
      preview* setting only on public repositories, so after publishing
      upload [`docs/assets/social-preview.png`](assets/social-preview.png)
      (1280×640) in Settings → General → Social preview.
- [x] **Done.** [CHANGELOG.md](../CHANGELOG.md) states what the first release
      contains (updated in this pass).

## The decision

- [ ] **Owner decision.** The owner has confirmed in writing exactly what becomes
      public.
- [ ] **Owner decision.** The repository is made public **only on that explicit
      instruction**, and the change is announced nowhere before the checks above
      are done.
