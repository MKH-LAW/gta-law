"""Extraction statuses. Only ``ok`` counts as a successful read.

``partial`` text exists but a person must look before relying on it (short,
garbled, or produced by OCR). ``empty`` and ``needs_ocr`` carry no text.
"""

from __future__ import annotations

from typing import Any

OK = "ok"
PARTIAL = "partial"
EMPTY = "empty"
NEEDS_OCR = "needs_ocr"
CONVERTER_MISSING = "converter_missing"
UNSUPPORTED = "unsupported"
FAILED = "failed"

ALL = (OK, PARTIAL, EMPTY, NEEDS_OCR, CONVERTER_MISSING, UNSUPPORTED, FAILED)
# Statuses whose text may be shown to a human (never admitted unreviewed).
CARRIES_TEXT = (OK, PARTIAL)
MIN_TEXT_CHARS = 100


def is_successful_read(result: Any) -> bool:
    """True only for a complete, non-garbled text read (status ``ok``)."""
    status = result.get("status") if isinstance(result, dict) else result
    return status == OK


def assess_text(text: str, min_chars: int = MIN_TEXT_CHARS) -> list[str]:
    """Technical quality signals. NOT proof of legal completeness."""
    warnings: list[str] = []
    stripped = text.strip()
    if len(stripped) < min_chars:
        warnings.append(f"short_text(<{min_chars} chars)")
    if stripped:
        if text.count("�") / max(len(text), 1) > 0.02:
            warnings.append("replacement_characters")
        visible = [c for c in stripped if not c.isspace()]
        letters = sum(1 for c in visible if c.isalpha())
        if visible and letters / len(visible) < 0.5:
            warnings.append("low_letter_ratio")
    return warnings


# Warnings that demote an otherwise long text from ``ok`` to ``partial``.
DEMOTING = ("short_text", "replacement_characters", "encoding_guessed")
