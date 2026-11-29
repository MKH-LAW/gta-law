# Licence options

**English** · Русский: не переведено

**Decision (2026-11-29): MIT, for code and documentation alike** — see
[`LICENSE`](../LICENSE). The owner chose the shortest permissive licence so
that anyone can reuse the toolkit for their own cases. The comparison below is
kept as the record of that choice. It is not legal advice.

## What needs a licence

| Part | Nature | Note |
|---|---|---|
| `tools/`, `extraction/`, `scripts/` | Code | Python, standard library for the core |
| `skills/`, `docs/`, `AGENTS.md` | Text instructions and documentation | May take a separate content licence |
| `templates/documents/`, `templates/vault/`, `examples/` | Templates and fictional data | Same |
| Third-party skills and tools | Not copied | Linked from [skills/THIRD_PARTY.md](../skills/THIRD_PARTY.md); they keep their own licences |

Dependencies are listed in [dependencies.md](dependencies.md) and in
`tools/DEPENDENCIES.md` and `extraction/DEPENDENCIES.md`. Check that each
dependency's licence is compatible with the choice. In particular, an AGPL or
GPL choice does not change the licence of programs such as Tesseract or Poppler
that are run as separate processes, but read their terms yourself.

## The three candidates

| | MIT | Apache-2.0 | AGPL-3.0 |
|---|---|---|---|
| Type | Permissive | Permissive with explicit patent grant | Strong copyleft, with a network clause |
| Others may use it commercially | Yes | Yes | Yes |
| Others may keep their changes private | Yes | Yes | Not if they offer it to users over a network: they must provide the source of the modified version |
| Patent grant | None stated | Explicit grant and termination on patent suit | Explicit grant |
| Notice duties | Keep the licence text and copyright line | Keep licence, notices and a statement of changes | Keep licence and copyright, provide source |
| Length and clarity | Very short | Longer, well understood by companies | Long; legal teams of some companies avoid it |
| Fits when | You want the widest adoption and do not mind commercial forks | You want wide adoption and a patent safety net | You want hosted derivatives (for example a legal-tech service built on this) to publish their changes |

### Points that matter for this project

- **Who is expected to use it.** If the aim is individual litigants, small
  practices and researchers, any of the three works. If the aim is also to let
  law firms and legal-tech companies embed it, MIT or Apache-2.0 removes
  friction; AGPL-3.0 often stops them.
- **Hosted versions.** A company could offer a hosted service built on this
  toolkit. Under MIT or Apache-2.0 it owes you nothing back. Under AGPL-3.0 it
  must publish its modified source. Weigh this against the risk of a hosted
  service handling other people's legal documents under the project's name.
- **Liability and reputation.** All three exclude warranty. None replaces a
  clear statement that the toolkit is not legal advice, which is already in the
  README and in every skill. Consider whether you want your name attached to
  forks that handle sensitive documents.
- **Patents.** Apache-2.0's explicit patent grant matters little for a project
  like this unless the owner expects contributions from companies.
- **Content.** Documentation, skills and templates can use a content licence
  such as CC BY 4.0 while the code uses one of the above. Keep it simple unless
  there is a reason to split. Russian legal templates built on public forms are
  in practice rarely protectable, but do not rely on that.
- **Contributions.** Decide whether contributors keep their copyright (the usual
  default) or sign a contributor agreement. Without either, relicensing later
  needs everyone's consent.
- **Russian law.** The licence text is written in English and the owner is in
  Russia. Ask a lawyer whether an English licence text is enough for the owner's
  purposes or whether a Russian-language note is needed.

## Other options (not recommended here)

- **MPL-2.0**: file-level copyleft; a middle path, less common.
- **Source-available or non-commercial licences** (for example the Elastic or
  PolyForm family): not open source; they restrict commercial use and conflict
  with an "open project" description.
- **No licence, public repository**: legally means all rights reserved; others
  may view and fork on the host but not reuse. Not recommended.

## Decision steps

1. Owner chooses the licence for the code and, if different, for documents and
   templates.
2. Add `LICENSE` (and `LICENSE-docs` if split), set the licence in
   `pyproject.toml`, add a short licence statement to the README.
3. Check every dependency's licence ([release-checklist.md](release-checklist.md)).
4. Record the decision in [CHANGELOG.md](../CHANGELOG.md).
