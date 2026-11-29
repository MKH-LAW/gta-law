# Recipes: optional extensions

Nothing here is required. The method, the vault, the tools and the extraction
queue work without any of it, offline, with plain-text search. A recipe adds a
capability and, usually, a risk. Read the matching section of
[`docs/optional-services.md`](../docs/optional-services.md) (what data leaves
the machine, licences, how to switch off) before you start one.

| Recipe | Adds | Data leaves the machine? | Licence note |
|---|---|---|---|
| [`hindsight/`](hindsight/) | Semantic, multilingual search over the vault's Markdown (local Docker stack). A non-canonical projection, never evidence. | No with the shipped defaults (loopback, no LLM). Yes if you configure a hosted LLM provider or a remote server. | Hindsight MIT; embedder MIT; default reranker Apache-2.0; Jina reranker CC BY-NC-4.0 is non-commercial and opt-in only. |
| [`typesafe/`](typesafe/) | Advisory suggestion of a document kind for one extract. Accuracy unmeasured. | **Yes**: the extract's text goes to a US cloud API. | Service terms, not a software licence. |
| [`graphify/`](graphify/) | An explorable graph of code or wiki pages. Not procedural relations. | Code: no. Prose and images: yes, to your assistant's provider. | Apache-2.0. |

Rules that apply to every recipe:

- Fictional or de-identified data until you have decided that real documents may
  be used. Never put real case data, keys or tokens in a recipe folder; `.env`
  files are ignored by Git.
- No recipe writes under `raw/`. Their output is a projection or a suggestion;
  the wiki and registries stay canonical.
- Each recipe says what was verified and what was not run. Believe those lists.
