"""Build-time patch for a pinned Hindsight image (not a runtime monkeypatch).

What it changes
    In ``hindsight_api/engine/cross_encoder.py`` it adds, right after the
    local reranker resolves its device, two lines that cast the model to
    float32 when the device is the CPU.

Why
    Some reranker checkpoints declare ``torch_dtype: bfloat16`` in their
    ``config.json`` (the Jina v2 multilingual reranker does). On a CPU without
    native bfloat16 support PyTorch falls back to a much slower path. float32
    is the fast path there. The default reranker of this recipe
    (BAAI/bge-reranker-v2-m3) declares float32, so the patch is NOT needed for
    it. It exists to reproduce the original deployment when the opt-in Jina
    reranker is used. See ``recipes/hindsight/PATCH.md``.

Applies to
    Hindsight 0.10.1 and 0.10.3 (checked against the upstream source of those
    tags). It deliberately refuses anything else: in 1.3.0 the anchor line sits
    one indentation level deeper, inside a conditional, and this edit would
    produce invalid or wrongly placed code.

Usage (inside the image build, as root)::

    python apply_cpu_fp32.py [path-to-cross_encoder.py]
"""

from __future__ import annotations

import sys
from pathlib import Path

DEFAULT_PATH = "/app/api/hindsight_api/engine/cross_encoder.py"

# The newline in front pins the anchor to exactly 8 spaces of indentation.
ANCHOR = "\n        self._device_type = resolve_model_device_type(self._model)\n"
PATCH = (
    "        # CPU BF16 fallback on AVX2 is much slower than float32.\n"
    "        if self._device_type == 'cpu':\n"
    "            self._model.model.float()\n"
)
MARKER = "self._model.model.float()"


def apply(path: Path) -> str:
    """Patch ``path`` in place; return ``"patched"`` or ``"already patched"``."""
    source = path.read_text()
    if MARKER in source:
        return "already patched"
    if source.count(ANCHOR) != 1:
        raise RuntimeError(
            "Cross-encoder patch anchor not found exactly once; this "
            "Hindsight version is not supported by the patch. Refusing."
        )
    path.write_text(source.replace(ANCHOR, ANCHOR + PATCH))
    return "patched"


def main(argv: list[str]) -> int:
    target = Path(argv[1]) if len(argv) > 1 else Path(DEFAULT_PATH)
    print(f"{target}: {apply(target)}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
