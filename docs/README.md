# Documentation index

**English** · [Русский](ru/README.md)

Start with the [README](../README.md) if you have not read it. Documents marked
"yes" in the RU column have a Russian translation in [`docs/ru/`](ru/README.md).

## Start here

| Document | What it gives you | RU |
|---|---|---|
| [quickstart.md](quickstart.md) | Ten minutes with the fictional demo vault | yes |
| [methodology.md](methodology.md) | The method for a non-developer: ideas, layers, who does what, configuration, glossary | yes |
| [architecture.md](architecture.md) | Components, data flow, trust boundaries (with a diagram) | yes |
| [privacy.md](privacy.md) | What stays local, what leaves the machine, what never to commit | yes |
| [limitations.md](limitations.md) | What is unverified, unmeasured or not implemented | yes |

## Install and configure

| Document | What it gives you |
|---|---|
| [install.md](install.md) | Installing the toolkit and its optional programs |
| [dependencies.md](dependencies.md) | Every package and program, versions and licences |
| [optional-services.md](optional-services.md) | External services that can be connected, and what each one sends out |
| [../recipes/README.md](../recipes/README.md) | The optional recipes themselves: Hindsight search, TypeSafe classifier, Graphify scratch copy |
| [../scripts/install.sh](../scripts/install.sh) | Creates `.venv` and installs the extras; `../scripts/check.sh` runs tests, lint and the privacy scan |
| [../tools/CONFIG.md](../tools/CONFIG.md) | Environment variables of the vault tools |
| [../extraction/CONFIG.md](../extraction/CONFIG.md) | Environment variables and flags of the extraction package |

## Use

| Document | What it gives you | RU |
|---|---|---|
| [tools.md](tools.md) | Graph builder, deadline rules, journal, command-line search | no |
| [dashboard.md](dashboard.md) | The local dashboard | no |
| [extraction.md](extraction.md) | Text extraction, OCR, source search, optional services | no |
| [skills.md](skills.md) | The five agent skills, installation, scenario tests, legal currency of each norm | no |
| [playbooks/README.md](playbooks/README.md) | From an incoming document to a monitored filing: process, status model, approval gates, monitoring, five channels | yes |
| [../templates/documents/README.md](../templates/documents/README.md) | Russian document templates | Russian only |
| [../AGENTS.md](../AGENTS.md) | The exact rules the agent follows | no |

## Design background

| Document | What it gives you |
|---|---|
| [extraction-adr-001.md](extraction-adr-001.md) | A proposed (not implemented) design for controlling legal assertions from source to answer |

## Project

| Document | What it gives you |
|---|---|
| [../CONTRIBUTING.md](../CONTRIBUTING.md) | Rules for changing the repository, the privacy scanner |
| [../SECURITY.md](../SECURITY.md) | Reporting and the security model |
| [../CHANGELOG.md](../CHANGELOG.md) | What changed |
| [licence-options.md](licence-options.md) | Why MIT was chosen over Apache-2.0 and AGPL-3.0 |
| [release-checklist.md](release-checklist.md) | What must be true before the repository goes public |

## Language policy

English first, with a Russian translation alongside. Each translation names the
English file and commit it was translated from; the English file wins when they
differ. Russian legal terms, names of bodies, forms and portals stay in Russian
inside English text. Document templates are Russian only.
