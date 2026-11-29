# Dependencies

Versions are those used when the tests were run (macOS, Python 3.14.8) or the
minimum the code relies on. Licences were read from the installed package
metadata or the Homebrew formula on 2026-11-29; they have not been reviewed by
a lawyer. Re-check them before any release.

## Python

| Package | Used for | Needed | Tested version | Licence |
|---|---|---|---|---|
| Python | everything | yes (3.11 or newer; suite run on 3.11.17, 3.13.16 and 3.14.8; POSIX only, because of `fcntl`) | 3.14.8 | PSF |
| PyYAML | front matter in `full_queue` | yes | 6.0.3 | MIT |
| MarkItDown | first-choice document conversion | optional; without it the built-in readers and Poppler/LibreOffice fallbacks are used | 0.1.7 | MIT |
| pytest | tests | development | 9.1.1 | MIT |
| ruff | lint | development | 0.15.20 | MIT |

Everything else is the standard library.

Known issue: MarkItDown 0.1.9 was reported to fail on every `.docx` on a
macOS machine ("Could not find the body element"), even on a plain
python-docx file. Tested here: 0.1.7 reads `.docx` correctly; 0.1.9 was not
reproduced in this repository. If MarkItDown fails on a Word file, the
built-in `.docx` reader takes over, the result is still `ok` with
`extraction_method: builtin_docx_fallback`, and the record carries the warning
`markitdown_error_fallback_used`. The failing attempt stays visible in
`attempts`. If both fail the status is `failed`, never a successful read. The
built-in reader does not read headers, footers or embedded images; those are
flagged. Pin MarkItDown to a version you have tested.

MarkItDown install notes. Install only the extras you need, for example
`markitdown[pdf,docx,xlsx,xls]`. Do not install `[all]` or the `az-*` and
`youtube-transcription` extras: they add cloud or network converters. This
repository calls MarkItDown with local file paths only, with no LLM client and
no Document Intelligence endpoint, and runs it in a separate subprocess so a
crash or timeout cannot take the pipeline down.

## External programs (separate processes, not bundled or linked)

| Program | Used for | Needed | Tested version | Licence |
|---|---|---|---|---|
| Poppler (`pdftotext`, `pdftoppm`, `pdfinfo`) | PDF text layer, page rendering, page count | for PDFs | 26.10.0 | GPL-2.0-only or GPL-3.0-only |
| Tesseract | OCR | for scans | 5.5.3 | Apache-2.0 |
| Tesseract language data `rus`, `eng` | Russian and English recognition | for scans | tessdata as packaged | Apache-2.0 |
| LibreOffice | `.doc` and `.odt` fallback | optional | not exercised here | MPL-2.0 (check the build you install) |
| ImageMagick (`magick`) | `--normalize` preprocessing in portal OCR recovery | optional | not exercised here | ImageMagick licence |

Because Poppler is GPL, it is invoked as a command and never imported or
redistributed from this repository. The same holds for the other programs.

Install examples (adapt to your system):

```bash
# macOS (Homebrew)
brew install poppler tesseract tesseract-lang
# Debian/Ubuntu
sudo apt install poppler-utils tesseract-ocr tesseract-ocr-rus tesseract-ocr-eng
```

## Optional services (not dependencies)

| Service | Role | Note |
|---|---|---|
| Hindsight | retrieval projection of the queue | Non-canonical. Local stack in [`recipes/hindsight`](../recipes/hindsight/README.md) (Hindsight MIT; default embedder MIT; default reranker `bge-reranker-v2-m3`, Apache-2.0). Jina rerankers are CC BY-NC-4.0 (non-commercial) and are an explicit opt-in only: never make one a default or hidden dependency, and review any `trust_remote_code` model before use. |
| TypeSafe | advisory document-kind classifier | Hosted API; document text leaves the machine. No measured accuracy. Review its terms before use. |

## For `pyproject.toml`

```toml
dependencies = ["PyYAML>=6"]

[project.optional-dependencies]
markitdown = ["markitdown[pdf,docx,xlsx,xls]>=0.1.7"]
dev = ["pytest>=8", "ruff"]
```

`python3 -m pytest tests/extraction` must work from the repository root with
no install step beyond these.
