# Optional services

The toolkit works with none of these. Each one is a separate decision: it adds a
capability, may send text away, and has its own licence. They are all off until
you do something explicit. The recipes (setup, configuration, limits) are in
[`recipes/`](../recipes/); this page is the part to read before using one.

> Not legal advice. Whether real case documents may be sent to a service is a
> question about your client agreements, professional secrecy and personal-data
> law (for Russian data, including the rules on transfer abroad). Decide it
> before you run anything on real material, and write the decision down.

## At a glance

| | Hindsight | TypeSafe classifier | Graphify |
|---|---|---|---|
| Adds | Semantic and multilingual search over the vault | A suggested document kind for one extract | An explorable graph of code or wiki pages |
| Kind | Self-hosted Docker stack | Cloud API | Local tool run inside your coding assistant |
| What is sent | Vault text, to **your** server | Text of one document, to the provider | Code: nothing. Prose and images: to your assistant's provider |
| Where it goes | Loopback by default | `api.typesafe.ai` (hosted in the US) | Your assistant's model provider |
| Switch for sending | `--allow-network` plus `GTA_HINDSIGHT_URL` | `--allow-external-document-text` plus `TYPESAFE_API_KEY` | You running `/graphify` on prose |
| Licence | MIT (software); models below | Provider terms | Apache-2.0 |
| Measured accuracy | None on Russian legal text | **None** | Not applicable (not an evidence tool) |
| Authority | Non-canonical projection | Advisory; human review always | Exploration only |

## What each service must never be used for

- As evidence. A Hindsight hit, a TypeSafe class or a Graphify edge is a lead.
  Open the snapshot or the original in `raw/sources/` first.
- To create, retype or promote a procedural relation, a canonical document, a
  filing status, a response or a missed deadline. Those need the evidence the
  rules in `AGENTS.md` ask for.
- To write under `raw/`, or into the vault except through the tools that are
  documented to do so.

## Hindsight

**What it adds.** Retrieval by meaning over the Markdown that the extraction
queue exports. Useful once the vault outgrows `wiki/index.md` plus plain-text
search.

**Data.** `full_queue feed` sends the text of vault Markdown to the server named
by `GTA_HINDSIGHT_URL`, and `source_search --hindsight` sends your question. With
the recipe's defaults the server is on `127.0.0.1`, runs no language model
(`HINDSIGHT_API_LLM_PROVIDER=none`, chunks-only), reads its models from disk with
downloads disabled, and keeps the database in a Docker volume. Nothing leaves the
machine. That changes if you:

- set an LLM provider: every document fed goes to that model. A model server on
  the same machine keeps it local; a hosted provider does not. The original
  deployment checked its provider before feeding; `feed` accepts a
  `provider_check` callable for the same purpose;
- point `GTA_HINDSIGHT_URL` at another host (the sync script refuses unless you
  set `GTA_HINDSIGHT_ALLOW_REMOTE=1`);
- publish the ports beyond loopback.

The model and its first download come from Hugging Face; that is a download of
public files, not an upload of yours (`scripts/fetch-models.sh`, run once).

**Licences (checked November 2026).**

| Component | Licence | Use |
|---|---|---|
| Hindsight (`vectorize-io/hindsight`) | MIT | 0.10.3 in the recipe; 1.3.0 is current upstream and untested here |
| `intfloat/multilingual-e5-small` | MIT | Default embedder |
| `BAAI/bge-reranker-v2-m3` | Apache-2.0 | Default reranker |
| `jinaai/jina-reranker-v2-base-multilingual` | **CC BY-NC-4.0** | Opt-in only; non-commercial use; needs `trust_remote_code` |
| `pgvector/pgvector` | PostgreSQL licence | Database image |

A non-commercial licence rules the Jina model out for a paid practice, however
good it is. `trust_remote_code` makes a model repository's Python run inside the
container; it is `false` by default and a checkpoint that needs it needs a code
review at a pinned revision first. Training-data licences of the Apache models
were not audited.

**Switch it off.** `docker compose down` in `recipes/hindsight/`; unset
`GTA_HINDSIGHT_URL` (every command that would talk to it then refuses); `docker
compose down -v` removes the stored projection, which can be rebuilt from the
vault at any time.

## TypeSafe classifier

**What it adds.** One suggested kind per extracted text, with probabilities,
to make the first sort quicker.

**Data.** The full extracted text of the document you name (up to 12,000
characters by default; longer input is refused, not cut) goes to the provider's
hosted API. The provider's privacy policy states that services are hosted in the
United States, that it will not train or fine-tune models on your input, and
that it will not disclose input to anyone but its service providers; retention is
"as long as reasonably necessary". Zero retention appeared only in a third-party
listing as an enterprise feature and was not confirmed. The result file keeps a
hash and counts, not the text.

**Consent.** Real documents need your explicit decision, per batch, because the
text can contain personal data of people who did not agree to this. The code
enforces a minimal version of it: it runs only with both the key in the
environment and `--allow-external-document-text` on the command line, one
document at a time, and refuses to overwrite a result.

**Accuracy.** Never measured. The 0.85 and 0.90 thresholds are untested
defaults. Treat every output as `needs_human_classification` until you have
scored it against your own labelled sample (recipe: "Before you trust it").

**Licence.** A hosted service under the provider's terms; no software licence
applies to the client in this repository (plain `urllib`). The website terms are
not API terms; read the ones in your account.

**Switch it off.** Unset `TYPESAFE_API_KEY` and revoke the key at the provider.

## Graphify

**What it adds.** A graph of how files or pages relate, with clusters and a
report, for exploring.

**Data.** Source code is parsed locally. Markdown, PDFs and images are read by
sub-agents of the assistant you run it in, so that text goes to that assistant's
provider, exactly as if you had pasted it. Use fictional or de-identified
material, or an approved provider.

**What a graph is not.** Its edges are extracted or inferred links, not
procedural relations. Never turn one into a `REL-*` row; use the relationship
index and its evidence rules.

**Licence.** Apache-2.0 for the version checked (0.9.123); the project moved
organisations and older listings differ, so check the licence of what you
install.

**Switch it off.** Do not run `/graphify` on prose. Uninstall with
`uv tool uninstall graphifyy` and delete the generated `graphify-out/`.

## Local-only checklist

Before any real document is touched by an optional service:

1. Which service, which exact files, which provider receives them?
2. Is that allowed by the client, your obligations and the law, and is the
   decision written down?
3. Is the destination yours (loopback or a host you operate), or someone else's?
4. Does the output stay advisory, with a human reading the source?
5. Can you switch it off and remove what it stored?
