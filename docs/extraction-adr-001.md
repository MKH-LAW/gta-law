# ADR-001: Controlling legal assertions from source to answer

**Status:** Proposed. This is a design proposal. It is not implemented in this
repository and it has not been tested.
**Date of the original proposal:** 2026-09-11 (generalised for this repository).

**Relation to this repository.** Here the vault and its procedural graph are
the canonical record, and the retrieval bank (Hindsight) is an optional,
non-canonical projection (see [extraction.md](extraction.md)). This ADR
describes a stricter structured registry that would sit between extraction and
any answer. It records the reasoning that motivated the queue's `review:required`
tag, the curation holds and the "evidence only" source search. Nothing in the
extraction package depends on it.

## Context and constraints

The retrieval bank stores sources and extracted assertions, not legally
established truth. A check that text or tags are equal does not check meaning.
Three failures were found in practice:

- the number of the challenged decision was stored in the registration field
  of the complaint against it;
- one extracted fact inherited all the procedural tags of a multi-purpose
  card;
- separate proceedings were mixed when an answer was composed or read aloud.

Constraints: keep the existing bank, the original files and the vault
unchanged; keep the configured LLM route; keep existing identifiers and the
import log; do not touch any other bank; no mass rewrite without versions and a
way back. All assertions already loaded and all new results fall under one
contract.

## Decision

Create a structured `legal_integrity` registry in a separate schema of a
relational store, and use the retrieval bank only as a search projection. The
registry is the authority for membership, number roles, evidence and
relations. The retrieval layer may propose candidates for an answer but must
not assign them to a proceeding by semantic closeness.

A single search-and-answer service applies the contract before any context is
given to a model and checks the result after generation. Direct access to the
bank remains a technical view of unverified data and is not protected legal
search. Every working client must be moved to the service for the boundaries
to hold.

### Data model

| Object | Content and constraints |
|---|---|
| proceeding | Stable internal ID of one specific proceeding: type, authority, level or instance. An enforcement proceeding is its own object, not a bucket for every case. |
| identifier | Type of number, original and normalised value, authority, year or namespace, period of validity, source. A material number is never replaced by a case number. |
| identifier_assignment | Whose number it is and in which role: own, registration of a filing, challenged act, mentioned document. The same string does not create identity. |
| document / file_variant | The legal document and separate versions or copies of its files: SHA-256, path, origin, text version. |
| source_span | Document or variant, page and/or text offsets, the exact fragment and the hash of its version. For OCR: a reference to the image and the recognition quality. |
| claim | One atomic assertion: subject, action or state, object, event date with precision or uncertainty, and whose argument or decision it is. |
| claim_scope | Link of the claim to a proceeding: primary membership, mention, or an explicit cross-proceeding relation. Evidence for the assignment is mandatory. |
| claim_evidence | One or more supporting or contradicting source spans. A derived card is not equal to the original. |
| event | Filing, receipt, registration, leaving without movement, correction, acceptance, return, refusal, answer, cancellation. Each event has its own source and date. |
| legal_relation | Typed link (appeals, answers, cancels, requires a new decision, and so on) with directed ends, evidence and a verification status. |
| validation / revision | Checked rules, errors, grounds for correction, versions and history. The verification status and the legal nature of the assertion are different fields. |
| projection | Mapping of a claim revision to a memory or document in the retrieval bank: version, hash, sync state and staleness. |

Most atomic assertions have one primary membership. A truly cross-proceeding
assertion is stored with an explicit relation and source, not forced onto one
proceeding. Undetermined membership is a valid verification state and forbids
presenting the assertion as established for a proceeding.

### Mandatory rules

1. Every assertion has an accessible source, a version and a specific fragment.
2. Membership is decided by identifiers and evidence, never by a surname, a
   shared entrepreneur, neighbouring files, similar text or an automatically
   inferred graph.
3. Registration is not acceptance; a scheduled hearing did not necessarily
   take place; a demand is not performance; a party's statement does not
   become a court's finding; not finding an answer is not proof that none exists.
4. The dates of the document, filing, registration, receipt and event are kept
   apart. An unknown date is never filled with the import date or the card date.
5. A number match is checked in its type, role and namespace. An unclear or
   contradictory number is not used as proof for merging records.
6. Contradicting sources are kept separate. Preferring one source is recorded
   as a review decision, not by deleting the inconvenient assertion.
7. `validated` means the transfer or membership of the assertion was checked,
   not that the argument it states is proven. `assertion_kind` is kept
   independently.
8. Re-extraction and migration are idempotent. Old versions stay available
   for audit; only an explicitly chosen, verified version is active for answers.

### Ingest path

Immutable source, then versioned text or OCR, then staging of assertions,
then assignment of roles and membership with evidence, then deterministic
checks, then a semantic check for ambiguous candidates, then
searchable / review / rejected, then the retrieval bank.

An LLM proposes structure and checks hard cases, but its confidence alone
never moves a record to searchable. Only cases with sufficient evidence pass
automatically; the rest stay in review. The same model repeating its own
output is not independent confirmation.

Ingest of existing files and OCR may continue; whether unverified assertions
may appear in legal answers is controlled separately. New results do not gain
trust merely because an import batch finished.

### Answer and read-aloud path

1. Identify the proceeding; if ambiguous, offer the alternatives instead of
   choosing silently. For an overview of several cases, build separate sections.
2. Find candidates in the bank using the strict filters available.
3. Check each candidate against the registry: active version, membership, role
   of the link, source, permitted status. Drop what fails.
4. Give the model only permitted assertions and their evidence. A source
   fragment that contains other cases is not passed whole without separation.
5. Return structured statements with claim IDs, proceeding IDs and evidence.
   Check the references, the numbers and the absence of unsupported jumps
   between cases.
6. On a contract violation do not show a coherent invented answer: restrict
   the output to verified assertions or say which data are unverified.
7. For voice, use the same verified statements with the proceeding named in
   every block, and check the retelling separately instead of merging an
   overview into free narrative.

### Migration of the whole current bank

- Snapshot the current facts, links and prepared requests; create a log.
- Inventory ALL documents, facts and links; collect identifiers in their roles.
- Assign membership and evidence to every fact; treat "uncertain" as not
  confirmed. Split composite cards into atomic assertions.
- For known errors use the retrieval layer's supported correction, or a
  reversible invalidation with a reason and history. Correcting text updates
  the embedding and derived links; it is not a plain string replacement.
- Update projections with version control. Reprocessing a document can change
  memory IDs, so references must be rebound and rechecked.
- Reconcile the number of source assertions with all final statuses. None may
  disappear without an explained mapping, rejection or archive entry.
- Test the contract on a control sample first, then migrate the whole bank.
  The sample tests the mechanism and does not replace a systemic migration.
- Switch every legal interface to the single service. Check that direct
  recall, old clients and the voice retelling cannot bypass it.

## Options and consequences

Extra tags alone are cheaper but do not separate facts inside a multi-purpose
document. A separate bank per case makes shared sources, changes of number and
cross-proceeding links harder and does not itself fix wrong extraction. A
separate strict registry with a controlled projection was chosen. It adds the
upkeep of a schema, migrations and a service, and in return gives checkable
rules, versioning, complete lists and explainable exceptions.

## Acceptance

- 100% of assertions accounted for in a final state; no unexplained loss.
- 100% of the assertions in a legal answer have checkable sources and scope.
- Control pairs: one entrepreneur with different cases; the same number at
  different authorities; material to case without losing history; several
  cases in one card; decision, then complaint, then answer; a wrong OCR; a
  correction followed by re-import.
- No control error in a number's role or a jump between cases reaches an
  answer. Semantic completeness and quality are measured separately from the
  structural guarantees; do not promise the absence of every model error.
- Test the whole answer, including the spoken retelling, not only the search
  output.

## Next steps

1. Implement the schema and a read-only audit of the current corpus with a
   coverage report.
2. Implement the validator and the controlled search and structured answer.
3. Add staging and a gate to the existing import, and reliable projection sync.
4. Run the versioned migration, the corrections and the control tests.
5. Switch the working clients, then check the whole path and the metrics.
