# Third-party skills and tools

The workflow this repository was extracted from also used four general-purpose skills that this repository
does **not** contain and does **not** copy. Install them from their own sources if you want them. Origins and
licences were checked on 2026-11-29 against the upstream repositories' licence files and GitHub metadata.

| Skill / tool | What it does in the process | Origin | Licence | Used by |
|---|---|---|---|---|
| **MarkItDown** (the tool; the original "markitdown" skill was a short local wrapper around it) | First-pass conversion of PDF and Office files to Markdown for evidence text | https://github.com/microsoft/markitdown (PyPI package `markitdown`) | MIT, copyright Microsoft Corporation | extraction (`extraction/`), `gosuslugi-collection` downstream step |
| **humanizer** | Optional editing pass that removes machine-writing patterns from prose | https://github.com/blader/humanizer (v3.1.0 inspected) | MIT, copyright 2025 Siqi Chen | optional last pass in `gosuslugi-fssp-submissions` and `russian-legal-drafting` (see caveat) |
| **pdf** (Codex skill) | Create, render and check PDFs (Poppler render, reportlab, pdfplumber/pypdf) | https://github.com/openai/skills, folder `skills/.curated/pdf` | Apache-2.0 (licence file in that folder; the repository root has no licence file) | final Word-to-PDF stage |
| **make-pdf** | Markdown to publication-quality PDF through a headless browser | https://github.com/garrytan/gstack, folder `make-pdf` (part of the gstack skill set) | MIT, copyright 2026 Garry Tan | optional; not required by any skill here |

## Install notes

- **MarkItDown** needs no vendoring. Use it ad hoc with `uvx --from 'markitdown[pdf]' markitdown <file.pdf>`
  (requires [uv](https://docs.astral.sh/uv/)), or `pip install 'markitdown[pdf]'` in the project's virtual
  environment. MarkItDown itself supports Python 3.10 to 3.14 (this toolkit needs 3.11). Write output to stdout or to approved derived notes; never create sidecar files
  beside source documents. If the output is empty, garbled or misses visual content, fall back to the
  fallbacks documented under `extraction/`.
- **humanizer**: clone the repository and copy its folder into your agent's skills directory (see
  "Installing skills" in `docs/skills.md`), or follow the install instructions in its README (it also ships a
  Claude plugin manifest). Check the current licence file when you install; keep its copyright notice with the copy.
  *Caveat:* it is an English-prose editor. Applying it to Russian legal text can change legal wording; the
  `russian-legal-drafting` rules (facts, quotations, numbers and requests unchanged) override it, and a human
  must read the result. Skip it for verbatim quotations.
- **pdf (Codex)**: copy `skills/.curated/pdf` from `openai/skills` into your Codex skills directory (the Codex
  `skill-installer` can do this). Keep its `LICENSE.txt` with the copy. It needs Poppler (`pdftoppm`) for rendering
  pages. Do not confuse it with other skills that are also called "pdf" (for example Anthropic's document skill
  of the same name, which has a different licence); the folder above is the one whose licence was checked.
- **make-pdf**: it belongs to the larger gstack set and expects that set's helper binaries (a headless browser and
  `bun`). Install the whole gstack set per its README if you want it. Nothing in this repository depends on it.

## Why these are not copied

Copying would make this repository redistribute other authors' work, require bundling their licence texts, and
freeze versions that those projects keep changing. Linking keeps provenance clear. If the owner later wants a
vendored copy, add it under its own licence file, with the upstream commit recorded.

## Not verified

- Transitive Python dependencies of MarkItDown were listed from package metadata on 2026-11-29 (see
  `docs/dependencies.md`); their licence texts were not read.
- The exact upstream commit of the local copies of `pdf` and `make-pdf` that the workflow used was not recorded;
  only the current upstream licence files were read.
