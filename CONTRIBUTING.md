# Contributing

**English** · Русский: не переведено

The repository is private for now, so these are working rules for the people
and agents who change it. They will apply to outside contributors once it is
public.

## The first rule: never commit real case data

No real names, case or proceeding numbers, addresses, phone numbers, e-mails,
INN, SNILS or passport numbers, scans, receipts, registries, extracted text,
databases, logs, screenshots or calendar exports. This holds for code, tests,
examples, skills, templates, documentation, commit messages and branch names.
Use invented values; the demo vault shows how (fictional bodies, `DEMO-` numbers,
"Образцов Образец Образцович").

A vault is not part of this repository. Keep your own vault, sources folder and
extraction working area somewhere else.

## Run the privacy scanner before every commit

```bash
python3 scripts/privacy/scan_repo.py --root .
```

It checks the work tree and the whole Git history for home-directory paths,
e-mail addresses, private IP addresses, key and token shapes, and phone, INN,
SNILS and passport-like numbers, and exits with status 1 if it finds anything.
Add your own list of forbidden terms with `--denylist <file>`, one term per line,
kept **outside** the repository. Use `--no-history` for a quick check of the tree
only. A line with the marker `scan-ignore` is skipped; use it only after review
and only for deliberate test data. A new or changed PDF or Word file is a finding
until you have read it (text and metadata) and listed its path and SHA-256 in
`scripts/privacy/reviewed-binaries.txt` (`shasum -a 256 <file>`).

The scanner is heuristic and will not catch a name it does not know. Read your
own diff before you commit.

## Working rules

- Work on a feature branch. Do not push to a shared branch without being asked.
- Conventional commits: `feat|fix|docs|refactor|test|chore: description`.
- Keep the code, its tests and its documentation in the same change.
- Update [CHANGELOG.md](CHANGELOG.md) for meaningful behaviour changes.
- The core tools use only the Python standard library. A new dependency needs a
  reason, a licence check and an entry in the dependency documents.
- No network code in the core. An optional integration is off by default, needs
  an explicit flag and a documented description of what data leaves the machine.
- Do not add MCP servers, vector databases, daemons or new file formats to a
  vault by default (`AGENTS.md`, "Tooling").
- Candidates are not facts. A feature that creates a link, a date or a status
  must require evidence and ship a test for the negative case.
- Skills and playbooks must not contain one person's habits as universal rules.
  Put them in a profile or in `docs/playbooks/owner-examples.md`, labelled.
- Every statute reference states its verification status and date. Every portal
  statement carries the month it was observed.
- Do not claim a capability the code does not have.
- Do not weaken a test, a linter rule or a type check to make a change pass; fix
  the cause.

## Checks

```bash
scripts/check.sh   # pytest, ruff and the privacy scan in one go
```

or, one by one: `python3 -m pytest`, `python3 -m ruff check .`,
`python3 scripts/privacy/scan_repo.py --root .`.

Report verification as the command and the observed result, and say what you did
not verify.

## Documentation and translations

- Documentation is English first, with a Russian translation in `docs/ru/` (and
  `README.ru.md`). Each English file starts with a language switch line; each
  translation starts with a line that names the English file and the commit it
  was translated from.
- When you change an English file that has a translation, update the
  translation in the same change if you can, or say in the commit message that
  it is out of date. The English file wins when they differ.
- Russian legal terms, names of bodies, forms and portals, and field values stay
  in Russian in the English text. Document templates are Russian only.
- Write for a reader who is not a developer. Prefer short sentences and
  concrete examples. No promotional wording.

## Security

See [SECURITY.md](SECURITY.md).
