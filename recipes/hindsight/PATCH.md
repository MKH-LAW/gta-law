# The CPU float32 patch: provenance

File: [`patches/apply_cpu_fp32.py`](patches/apply_cpu_fp32.py). Off by default
(`APPLY_CPU_FP32_PATCH=0`).

| | |
|---|---|
| What it changes | In `hindsight_api/engine/cross_encoder.py`, after the local reranker calls `resolve_model_device_type(self._model)`, it adds `if self._device_type == 'cpu': self._model.model.float()`. Nothing else. |
| Why | The Jina reranker v2 checkpoint declares `torch_dtype: bfloat16` in its `config.json`. On a CPU without native bfloat16 (the original machine had AVX2 only) PyTorch uses a much slower fallback; float32 is the fast path. |
| Not needed for | `BAAI/bge-reranker-v2-m3` (declares `float32`) and `rrf` (no model). Leave the patch off for the default setup. |
| Upstream versions | Source-checked against the tags `v0.10.1` and `v0.10.3` of `vectorize-io/hindsight` (one anchor line, 8-space indent, identical in both). In `v1.3.0` the anchor sits inside a conditional at 12 spaces; the script refuses to patch it there. |
| Safety | A build-time edit of one file in the image, not a runtime monkeypatch. It refuses to run unless the anchor appears exactly once, is idempotent, and the Dockerfile runs it with no network and then `uv pip check`. |
| Origin | Re-implementation of a small build step from a working private deployment. The anchor and the two inserted lines are the same; the idempotence check, the leading-newline anchor and the version notes were added for this recipe. |
| What was run | The script was run on copies of the upstream `cross_encoder.py` of v0.10.1, v0.10.3 and v1.3.0: patched, patched, refused; the patched files compile. A second run on a patched file reports "already patched". **Not** run: an image build, a model load, a speed comparison (no Docker or model files in the authoring session). The "float32 is faster on this CPU" statement is the original operator's observation, not re-measured here. |

Upstream moves fast (1.3.0 was released in November 2026). Treat the patch as
tied to 0.10.x. When you move to a newer Hindsight, first check whether the
upstream code still casts the model badly for your checkpoint; it may have
gained its own option (1.3.0 has `HINDSIGHT_API_RERANKER_LOCAL_FP16`, for the
opposite direction), and re-derive the patch rather than loosening the anchor.
