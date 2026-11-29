# Hindsight recipe: a local search projection of the vault

Optional. The vault, its registries and plain-text search are enough to run
the method; nothing in the core depends on this. Hindsight adds semantic and
multilingual retrieval over the Markdown the extraction queue exports, so a
question such as "where did a body say it would answer within thirty days?" can
find a passage without knowing its exact words.

**Hindsight is a non-canonical search projection, not evidence.** A hit is a
pointer. Open the snapshot or the `raw/sources/...` original before you rely on
it, and never record a filing, a response or a deadline from a Hindsight answer
alone (`AGENTS.md`, absolute rules 2, 3 and 6).

What you get: one `docker compose` stack (PostgreSQL with pgvector, and the
Hindsight API plus control-plane UI), CPU only, bound to `127.0.0.1`, with
local multilingual embeddings and no language-model provider.

## Contents

| File | Purpose |
|---|---|
| [`docker-compose.yml`](docker-compose.yml) | Database + Hindsight, loopback ports, resource limits. |
| [`Dockerfile`](Dockerfile) | Pins the upstream version; optional CPU float32 patch. |
| [`patches/apply_cpu_fp32.py`](patches/apply_cpu_fp32.py), [`PATCH.md`](PATCH.md) | The patch and its provenance. |
| [`env.example.txt`](env.example.txt) | Every setting, without secrets. |
| [`scripts/fetch-models.sh`](scripts/fetch-models.sh) | Downloads pinned model files (large; run once). |
| [`scripts/sync-vault.sh`](scripts/sync-vault.sh) | Projects the vault into the server. |

## Choices and why

| Part | Default | Licence | Note |
|---|---|---|---|
| Hindsight | `0.10.3` image | MIT | Latest upstream is 1.3.0 (24 Nov 2026). This recipe is reviewed against 0.10.x only; moving to 1.x is a separate, backed-up migration. |
| Embeddings | `intfloat/multilingual-e5-small`, ONNX, 384 dim | MIT | Needs the `query: ` and `passage: ` prefixes; the compose file sets them. About 470 MB. |
| Reranker | `BAAI/bge-reranker-v2-m3` | Apache-2.0 | Plain XLM-RoBERTa, no custom code, float32. About 2.3 GB and slow on a CPU, hence `RERANKER_MAX_CANDIDATES=50`. Set `HINDSIGHT_API_RERANKER_PROVIDER=rrf` for no model at all. |
| Jina reranker v2 | not installed | **CC BY-NC-4.0** | Non-commercial only: do not use it for paid or firm work. It also ships its own Python code, which needs `trust_remote_code`. Explicit opt-in in `env.example.txt`, with the fetch flag `WITH_JINA_NONCOMMERCIAL=1` and the patch. |
| LLM | `none` | n/a | Chunks-only mode: text is split, embedded and stored. No fact extraction, no observations, and `reflect` returns HTTP 400. Nothing is sent to a provider. |
| Text search | `native`, language `simple` | n/a | Avoids an English-only stemmer on Russian text. |
| `trust_remote_code` | `false` | n/a | A checkpoint that needs it runs code from its model repository inside the container. Review that code at a pinned revision before switching it on. |

`bge-reranker-v2-m3`'s own licence is Apache-2.0; the licences of the data it
was trained on were not audited here. The small multilingual cross-encoder
`cross-encoder/mmarco-mMiniLMv2-L12-H384-v1` (Apache-2.0 on its card) is a
lighter alternative, but it is trained on a machine translation of MS MARCO,
whose published terms are research-oriented and non-commercial (not audited
here). It is not used for that reason.

## Steps

1. Download the models (needs internet; about 2.8 GB):
   ```bash
   pip install "huggingface_hub[cli]"
   recipes/hindsight/scripts/fetch-models.sh
   ```
2. Configure:
   ```bash
   cd recipes/hindsight
   cp env.example.txt .env
   # fill in HINDSIGHT_DB_PASSWORD, HINDSIGHT_API_TENANT_API_KEY, HINDSIGHT_CP_ACCESS_KEY
   # (generate each yourself, e.g. openssl rand -hex 32)
   docker compose config --quiet      # validates the file
   docker compose up -d --build
   curl -s http://127.0.0.1:8888/health
   ```
3. Project the vault (sends the vault's Markdown text to the server in the
   command; with the loopback URL it stays on this machine):
   ```bash
   export GTA_VAULT_ROOT=/path/to/vault
   export GTA_HINDSIGHT_API_KEY=<the HINDSIGHT_API_TENANT_API_KEY value>
   recipes/hindsight/scripts/sync-vault.sh
   ```
   The script refuses a non-loopback `GTA_HINDSIGHT_URL` unless you also set
   `GTA_HINDSIGHT_ALLOW_REMOTE=1`. It runs `python3 -m extraction.full_queue
   prepare` (local) and `feed --allow-network`; see `docs/extraction.md` for
   retries, holds and curation.
4. Search: `python3 -m extraction.source_search "question" --hindsight
   --allow-network`.

`GTA_HINDSIGHT_URL` includes the API prefix: `http://127.0.0.1:8888/v1/default/banks`
(the client appends `/<bank>/memories`).

## Switching it off

`docker compose down` stops it; `docker compose down -v` also deletes the
database volume, which is only a projection and can be rebuilt from the vault.
Unset `GTA_HINDSIGHT_URL`: every command that talks to it then refuses to run.

## Turning on an LLM

Only if you need facts extracted and `reflect`. Every document you feed is sent
to that model. A model server on this machine keeps it local; a hosted provider
does not. Read [`docs/optional-services.md`](../../docs/optional-services.md)
first. Whatever the provider, the toolkit's `feed` takes a `provider_check`
callable so you can refuse to run when the server is configured for a route you
have not approved.

## What was and was not verified

- Verified: upstream licences and versions (above), the environment variable
  names against the `v0.10.3` source (`config.py`), the patch against the real
  upstream source (see `PATCH.md`), shell syntax of the scripts.
- Not run: `docker compose config`, an image build, the stack, a model download,
  a feed or a search. The authoring session had no Docker and avoided the
  multi-gigabyte downloads. Expect to adjust small things on the first run.
- Unknown: reranker latency on your CPU; whether a given bank is created
  automatically on the first `feed` (check the first response); retrieval
  quality on Russian legal text (no benchmark was run).
