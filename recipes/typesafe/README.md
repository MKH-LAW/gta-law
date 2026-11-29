# TypeSafe recipe: advisory document-kind suggestion

Optional and **off by default**. It suggests a document kind (order, court
ruling, complaint, claim, motion, application, notice, receipt, evidence or
unclassified) for one extracted text, to speed up the first sort of a pile.
The code is `extraction/typesafe_document_classifier.py`; this folder only
explains how to run it safely.

## Read this first

- **It is a cloud API.** Running it sends the text of the document to
  `api.typesafe.ai`. For a real case file that means personal data, and
  possibly material under professional secrecy, leaves your machine for a
  United States service. Use fictional or de-identified text until you have
  decided, in writing, that real documents may go. See
  [`docs/optional-services.md`](../../docs/optional-services.md).
- **Its accuracy is unmeasured.** No labelled sample was ever scored. The
  thresholds 0.85 (kind confidence) and 0.90 (evidence probability) are untested
  defaults. The model, named `jev-latest` in the code, was in early access when
  checked in November 2026.
- **A person decides.** The best possible outcome is
  `candidate_for_human_review`. The tool never edits a source, a snapshot, a
  tag, a relation, or `review:required`.
- **Not a legal classification.** "Complaint" here means "this text looks like
  one", not that it was filed, received or answered.

## Setup

1. Get an API key from the provider's console. Keep it in your password manager
   or secret store, not in a file in the vault or this repository.
2. Export it for one shell session only:
   ```bash
   export TYPESAFE_API_KEY=...        # never commit; never put in a vault page
   ```
   [`config.example.txt`](config.example.txt) lists the variables and flags.
3. Run it on one extracted text at a time. The output file must be new; the tool
   refuses to overwrite one:
   ```bash
   python3 -m extraction.typesafe_document_classifier \
     --input /path/to/extracted-text.txt \
     --document-id DOC-2030-000001 \
     --output /path/to/new-result.json \
     --allow-external-document-text
   ```
   Input longer than `--max-chars` (12,000 by default) is rejected, not
   truncated. The result stores the SHA-256 of the extracted text and character
   counts, not the text.

## Before you trust it on real work

1. Take a sample of documents you have already classified by hand, at least a
   few dozen per kind, from a set you are allowed to send.
2. Run the tool on them and compare. Count wrong "kind" answers at the 0.85
   threshold, and how often `candidate_for_human_review` was wrong.
3. Only then decide whether the thresholds mean anything for your documents.
   Keep reading every result either way.

## Switching it off

Do not set `TYPESAFE_API_KEY`, and never pass `--allow-external-document-text`.
Without both, nothing is sent. To remove it for good, delete the key at the
provider and unset the variable.

## Licence and terms (checked November 2026)

- The client in this repository is ordinary Python using `urllib`; no SDK.
- Provider privacy policy: services hosted in the United States; the policy
  says it will not train or fine-tune models on your Input and will not disclose
  Input to third parties other than its service providers; personal data is kept
  "as long as reasonably necessary". The website terms are written for the
  site, not the API, so read the terms in your account before sending anything.
  A third-party listing says zero data retention is an enterprise feature; that
  was not confirmed from the provider's own pages. Ask the provider in writing
  if retention matters to you.
