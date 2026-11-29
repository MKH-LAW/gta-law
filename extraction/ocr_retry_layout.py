"""Try alternate Tesseract page-segmentation modes on weak OCR pages.

Re-reads already rendered pages whose confidence was below the acceptance
threshold with modes 6 and 11 and keeps the better text only when it is both
more confident and long enough. It never edits the queue state: a person
inspects the pages first. A higher score does not verify legal facts.
"""

from __future__ import annotations

import json
import sys

from . import ocr_engine
from .config import Config, from_env
from .ocr_queue import MIN_CHARS, MIN_PAGE_CONFIDENCE

REASON = "insufficient text or low OCR confidence"
MODES = (6, 11)


def retry_weak_pages(cfg: Config) -> None:
    ocr_engine.require_binaries(cfg, ["tesseract"])
    root = cfg.ocr_dir
    state = json.loads((root / "state.json").read_text())
    for sha, entry in state.items():
        if entry.get("reason") != REASON:
            continue
        folder = root / sha
        pages = json.loads((folder / "pages.json").read_text())
        for page in pages:
            if page["confidence"] >= MIN_PAGE_CONFIDENCE:
                continue
            image = folder / f"page-{page['page']}.png"
            if not image.exists():
                # Raster sources are OCRed in place, not rendered per page.
                originals = sorted(folder.glob("source.*"))
                if not originals:
                    continue
                image = originals[0]
            for mode in MODES:
                out = folder / f"page-{page['page']}-psm{mode}"
                text, conf = ocr_engine.run_tesseract(cfg, image, out, mode)
                print(sha[:12], page["page"], mode, round(conf, 2), len(text), flush=True)
                if conf > page["confidence"] and len(text.strip()) >= MIN_CHARS:
                    page.update(
                        text=text,
                        confidence=round(conf, 2),
                        segmentation_mode=mode,
                    )
            ocr_engine.atomic_json(folder / f"page-{page['page']}.json", page)
        ocr_engine.atomic_json(folder / "pages.json", pages)


def main(argv: list[str] | None = None) -> int:
    import argparse

    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--vault")
    p.add_argument("--work")
    a = p.parse_args(argv)
    retry_weak_pages(from_env(vault=a.vault, work=a.work))
    return 0


if __name__ == "__main__":
    sys.exit(main())
