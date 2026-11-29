#!/usr/bin/env bash
# Download the model files the compose file mounts from ./models.
#
# This is the only step that needs the internet and large downloads
# (about 0.5 GB for the embedder, about 2.3 GB for the default reranker).
# Run it once, on a machine with a connection; afterwards the stack runs
# offline (HF_HUB_OFFLINE=1). Revisions are pinned, so you get the exact files
# these recipes were reviewed against. Check the licence again when you bump one.
#
#   intfloat/multilingual-e5-small    MIT
#   BAAI/bge-reranker-v2-m3           Apache-2.0
#   jinaai/jina-reranker-v2-base-multilingual   CC BY-NC-4.0 (opt-in only)
#
# Needs: pip install "huggingface_hub[cli]"   (provides the `hf` command)
set -euo pipefail

here="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
models="${MODELS_DIR:-$here/models}"

E5_REV=614241f622f53c4eeff9890bdc4f31cfecc418b3
BGE_REV=953dc6f6f85a1b2dbfca4c34a2796e7dde08d41e
JINA_REV=9cfeff2df7d40d1b78e75e5e9cebec92a99813c9

command -v hf >/dev/null || {
  echo "hf command not found: pip install 'huggingface_hub[cli]'" >&2
  exit 1
}
mkdir -p "$models"

echo "Embedder: intfloat/multilingual-e5-small @ $E5_REV"
hf download intfloat/multilingual-e5-small --revision "$E5_REV" \
  --local-dir "$models/multilingual-e5-small" \
  --include "onnx/model.onnx" "onnx/config.json" "config.json" \
            "tokenizer.json" "tokenizer_config.json" \
            "special_tokens_map.json" "sentencepiece.bpe.model"

echo "Reranker: BAAI/bge-reranker-v2-m3 @ $BGE_REV"
hf download BAAI/bge-reranker-v2-m3 --revision "$BGE_REV" \
  --local-dir "$models/bge-reranker-v2-m3" \
  --include "config.json" "model.safetensors" "tokenizer.json" \
            "tokenizer_config.json" "special_tokens_map.json" \
            "sentencepiece.bpe.model"

if [ "${WITH_JINA_NONCOMMERCIAL:-0}" = "1" ]; then
  echo "Jina reranker v2 @ $JINA_REV  (CC BY-NC-4.0: non-commercial use only)"
  hf download jinaai/jina-reranker-v2-base-multilingual --revision "$JINA_REV" \
    --local-dir "$models/jina-reranker-v2-base-multilingual"
fi

echo "Done. Files are in $models"
