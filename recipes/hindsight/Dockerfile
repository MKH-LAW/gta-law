# Hindsight image for a CPU-only machine.
#
# Builds on the upstream image, pinned by version. For anything beyond a trial,
# pin the base by digest as well:
#   docker buildx imagetools inspect ghcr.io/vectorize-io/hindsight:0.10.3
#   then use  --build-arg HINDSIGHT_BASE=ghcr.io/vectorize-io/hindsight@sha256:...
#
# The CPU float32 patch is OFF by default. It only matters for reranker
# checkpoints that declare bfloat16 (the opt-in Jina reranker); the default
# reranker does not need it. See PATCH.md.
ARG HINDSIGHT_VERSION=0.10.3
ARG HINDSIGHT_BASE=ghcr.io/vectorize-io/hindsight:${HINDSIGHT_VERSION}
FROM ${HINDSIGHT_BASE}

ARG APPLY_CPU_FP32_PATCH=0

USER root
COPY patches/apply_cpu_fp32.py /opt/gta/apply_cpu_fp32.py
# No network is needed (or allowed) for this step; the check afterwards fails
# the build if the patch left the Python environment inconsistent.
RUN --network=none if [ "$APPLY_CPU_FP32_PATCH" = "1" ]; then \
      /app/api/.venv/bin/python /opt/gta/apply_cpu_fp32.py \
      && uv pip check --python /app/api/.venv/bin/python ; \
    else echo "CPU float32 patch not requested"; fi
USER hindsight
