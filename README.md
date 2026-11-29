<div align="center">

<img src="docs/assets/banner-miami.png" alt="GTA Law: legal skills for AI agents" width="100%">

<br>

[![Русский](https://img.shields.io/badge/Читать%20на-Русском-f52780?style=for-the-badge)](README.ru.md)
[![English](https://img.shields.io/badge/Read%20in-English-ff8650?style=for-the-badge)](README.md)

<br>

![Python](https://img.shields.io/badge/python-3.11%2B-3776AB?logo=python&logoColor=white)
![Claude Code](https://img.shields.io/badge/agent-Claude%20Code-D97757)
![Codex](https://img.shields.io/badge/agent-Codex-111111)
![Version](https://img.shields.io/badge/version-0.1.0-blue)
[![CI](https://github.com/MKH-LAW/gta-law/actions/workflows/ci.yml/badge.svg)](https://github.com/MKH-LAW/gta-law/actions/workflows/ci.yml)
[![Licence: MIT](https://img.shields.io/badge/licence-MIT-1f4e46.svg)](LICENSE)
![Local-first](https://img.shields.io/badge/data-local--first-1f4e46.svg)

**Court skills for AI agents: run court cases and correspondence with state bodies with an agent doing the heavy lifting.**

</div>

---

## Contents

1. [About the project](#-about-the-project)
2. [How it came about](#-how-it-came-about)
3. [Costs and models](#-costs-and-models)
4. [The big picture](#-the-big-picture)
5. [The method: the vault and document links](#-the-method-the-vault-and-document-links)
6. [A document's path: 15 stages](#-a-documents-path-15-stages)
7. [Statuses and approval gates](#-statuses-and-approval-gates)
8. [Agent skills](#-agent-skills)
9. [Tools](#-tools)
10. [Text extraction and OCR](#-text-extraction-and-ocr)
11. [Filing channels and monitoring](#-filing-channels-and-monitoring)
12. [What data leaves your computer](#-what-data-leaves-your-computer)
13. [What is in the repository](#-what-is-in-the-repository)

---

## 📖 About the project

**Anyone in Russia can end up facing an unfair court, a corrupted bailiff or a lazy state body. This toolkit lets you handle it with an AI agent, and spend far less doing it.**

It is a set of ready-made skills for AI agents, plus tools, document templates and a database: everything needed to run court cases and correspondence with state bodies. I built it over three years on my own cases, and it works: the cases are closed.

What I wanted from it:

- **Support people in the same situation.** Take all of it or any part of it, and skip the years I spent working it out.
- **Spend less on lawyers.** The agents analyse documents, draft, review, track deadlines and file. You decide.
- **Spend less on tools.** Free and open-source solutions wherever possible, cheap models where a model is needed, and no requirement for top-tier subscriptions. See [Costs and models](#-costs-and-models).

It is free and open (MIT). There is nothing to buy and nothing to subscribe to.

The diagrams are drawn in English and each one carries its own legend. The colours mean the same everywhere:

| Colour | Meaning |
|---|---|
| 🟨 yellow | A step done by a person: a decision, a signature, a confirmation |
| 🟦 blue | A step done by the agent or a tool |
| ⬜ grey | Data: files, registries, databases |
| 🟥 red | A stop, a ban, an error |

---

## 🧭 How it came about

Four years ago I came under sharp pressure from state bodies, through the courts and through court bailiffs.

It began simply. I missed part of the documents sent to me: I live outside Russia, and letters were going to an address where I no longer was. There were some notices, they looked like nonsense, and I ignored them. A year later it all unfolded: the bailiffs wrote that I had a problem and owed a certain amount.

The details are not the point. What matters is this: **anyone can end up in such a situation.** Loans, debt collectors, alimony, property cases, disputes with the state over unfulfilled rights, land law: there are very many laws under which a claim can be brought against a person today. I had to deal with all of those claims.

![How the project came about](docs/diagrams/01-journey.svg)

### 💼 Step one: lawyers

The obvious first move is a lawyer. For me it was neither cheap nor reliably effective:

- Lawyers have a lot of work, and your case does not get much attention.
- It cost **350 thousand roubles per court case**. Three cases came to roughly **a million roubles**.
- One case went wonderfully. In the other two, as I understood later, little was done.

And the system itself is peculiar. When you start to argue with the modern Russian legal system (and arguing gets harder every year), you meet a wall of excuses and brush-offs: "we did this, and you did not do that", "bring us such-and-such a certificate", "we will not consider your appeal". There are plenty of reasons why you should pay, and the more the better.

### 💬 Step two: ChatGPT and Claude

Then ChatGPT and Claude arrived. At first the work looked like this:

![The chat loop: analyse, check, repeat](docs/diagrams/chat-loop.svg)

The analysis was not always right. A sensible plan for one document took several iterations: successive, recursive improvement of the analysis, comparison with the laws in force, a search for what the document had got wrong.

And, believe me, a great deal is done wrong. It is done wrong in the courts: any court and its secretariat are woven out of violations. The same goes for the actions of judges, of the Moscow City Court, of bailiffs, of the prosecutor's office. **In my experience, 95% of the documents I received from these institutions over the last three years contained direct, obvious violations of the law.** At every level: district court, city court, even appeal courts.

Many people do not see this and give up after the first refusal. But **the road is mastered by the one who walks it**. In manual mode ChatGPT and Claude gave me theses and drafted documents.

At first the formatting was terrible. Then Claude learnt to produce quality legal documents: it mastered Word from a template, and that was a lifesaver.

### ⚙️ Step three: time goes into routine

The next bottleneck was me. Most of my time went on doing by hand:

- stuffing documents into Claude;
- getting documents back and formatting them correctly;
- printing;
- signing, or filing an appeal through Gosuslugi: logging in, navigating, sending, downloading.

By then proper agent systems had appeared, and about a year ago I moved to **Claude Code**. The volume of documents from courts and state bodies was already large. At first it was a small folder on my laptop. Then I started losing track: which documents had been answered, what had been filed and what had not.

### 🗃️ Step four: the vault

That is how the **vector database** appeared; it is part of this project too. Put every document you receive into it. A small local embedding model processes them, the texts are recognised and link graphs are built. A proper vector database at its best.

Tools followed, so that agents can work with the database, get the information they need and use it further. Then came methods of deadline control.

### 🔄 Step five: the pipeline

At some point the pipeline started working well. The agents themselves:

![The automated court pipeline](docs/diagrams/02-pipeline.svg)

- write documents;
- review what was written and find the blunders;
- write statements of claim and assemble all the attachments;
- log in to court sites, including the Sud.RF and Moscow City Court sites, and **file the documents there after your confirmation**; where a court takes documents through Gosuslugi (the Supreme Court, for example), they file there;
- send documents for signing in Gosklyuch through the Gosuslugi site and download the signed versions;
- download rulings and track changes in cases.

The one thing I have not tried to automate is Gosklyuch itself. That is not the first priority.

**The whole algorithm is automated:** receiving documents, working with them, writing and filing objections, statements of claim and motions, reminders. The entire court process.

#### Filing on court sites is a craft of its own

- Even filling in the form is a unique and intricate process. Every court sets its own requirements for filings, and meeting them takes effort. Completing the submission template on the Sud.RF site is not a trivial job.
- The questions around it are just as real: which court to apply to, which state duty to attach, and whether it can be left unpaid at all.
- All of this is part of the process, not an afterthought. The [Sud.RF channel playbook](docs/playbooks/channels/sudrf-gas-pravosudie.md) fixes what to check on the form, including the competent court and the fee motion with its documents.

### 📈 How it turned out in practice

- Over these three years about **twenty to thirty court administrative claims** were filed, both under the Code of Administrative Procedure (KAS) and under civil law.
- As a result of this work there were **more than twenty court hearings**. **Seven of them ended in favourable decisions**. The hearings took place in district courts, in the Moscow City Court and in cassation, at the Second Cassation Court of General Jurisdiction.
- Courts did not accept some of the documents. For the rejected ones, tools were found for setting everything up correctly.
- I have lived outside the Russian Federation all this time, so all the work was remote: remote motions to review case materials, documents received electronically, electronic signatures. That made the process a little harder and reduced the risks of dealing with the state system: I knew nobody would show up tomorrow asking "what do you think you are doing here".
- At present the pipeline works. Courts accept these documents and respond. If they do not, there are tools that push the courts to act: the judges' qualification collegium, the collegium at the Supreme Court, and much else.

**It all ended quite wonderfully: the court cases are closed, the bailiffs dropped all their collection and lifted all restrictions.**

### 🎁 Why I am sharing this

I could have stopped there. But three years of this work took the legal readiness of my agents to a new level, and keeping that to myself seemed wrong. Someone is in the same position right now. Instead of reinventing the wheel, take a set of ready-made skills.

- Take it **in full** or **in parts**.
- Use the pieces **separately** or **all together**.
- You **do not have to** build the database offered here. But once you reach a certain volume of claims and dealings with state bodies, you will need it anyway.
- You do not need a big budget. See the next section.

---

## 💸 Costs and models

Keeping spending low, on lawyers and on tools, was a goal from the start. The scheme does not depend on one vendor or one subscription: it is rules in `AGENTS.md`, skills, playbooks, Markdown, SQLite and Python. Any agent that can read the rules and run commands can drive it, including Chinese models, local models and free models connected through OpenRouter.

I run it on Claude Code and Codex. With other models, expect to tune things and to watch the output more closely. That is what the approval gates and the independent review are for: they catch what a weaker model gets wrong.

### What runs on what

| Part | Economy | Maximum speed and quality |
|---|---|---|
| Agent: reads the rules, runs the tools, drafts | Claude Code or Codex on a basic plan; cheap Chinese models (DeepSeek, Qwen, Kimi, GLM) through their own APIs or OpenRouter; free models on OpenRouter; local models on your own machine | Claude Code or Codex with the strongest models on top-tier plans |
| Independent self-review | A fresh session of the same cheap model, as the skill prescribes | A stronger model, ideally from another vendor |
| Text extraction and OCR | MarkItDown, Poppler, LibreOffice, Tesseract (rus+eng): free, local | The same |
| Search over documents | Plain-text search and the local SQLite index: free | Hindsight with a reranker, see below |
| Database, CLI, dashboard | SQLite, DuckDB, the Python standard library: free, local | The same |

### Embeddings and Hindsight

Hindsight is optional: without it, `source_search` and the SQLite index already search the vault. But I recommend it: Hindsight has shown itself very well in my work and has earned its place.

| Situation | Embedding model | Where it runs | Cost |
|---|---|---|---|
| Free and private | `multilingual-e5-small` (MIT, the recipe's default) with the `bge-reranker-v2-m3` reranker (Apache-2.0); Hindsight in chunks-only mode, no LLM | Locally, on CPU | Free |
| A regular flow, no thousands of documents to process | Cheap models such as Nemotron 3.5 (for example `nemotron-3.5-embed-1b`) | Provider API or OpenRouter | Cheap |
| Everyday work | Gemma (EmbeddingGemma): works very well; I used it and still use it | Locally or through an API | Free locally |
| A large archive, thousands of documents | ChatGPT Luna, the most basic tier, in regular mode: this is what I used | Cloud | Low |

Anything that is not local sends the text of your documents to that provider. Decide that before you feed real documents; see [What data leaves your computer](#-what-data-leaves-your-computer).

### Three budgets

| Budget | Agent | Embeddings | Fits |
|---|---|---|---|
| Zero | Free OpenRouter models or local models | The local default | A few cases, with every draft checked closely by you |
| Economy | Basic plan of Claude Code or Codex, or a cheap Chinese API | The local default, Gemma or a Nemotron-class model | A steady flow of documents |
| Maximum | The strongest models on top-tier plans | ChatGPT Luna on a large archive | Many cases at once, the fastest drafting |

### What I actually used, honestly

This is the real stack, not a wish list. Where I have an impression and no measurement, I say so. I give no prices: they change too often.

**What saves money**

| Layer | What I used | What it saves | Honest note |
|---|---|---|---|
| Writing legal text | Sonnet 5.5 | Money: a mid-tier model instead of the top tier | It wrote legal texts best for me. The top Claude tier (the latest Fable) and even Opus were not the best at drafting legal text. It is the same on the OpenAI side: Astra wrote terrible texts, and the current Terra model did well. My guess at the reason: the strongest models try to contribute too much of their own and drift away from clear boundaries and instructions, which is the opposite of what legal drafting needs. This is my impression from my own documents, not a benchmark: test on your own sample. |
| Agent | Claude Code and Codex | Subscription money: the scheme does not need top-tier plans | I have run it only on these two. Other models are untested by me. |
| Text extraction and OCR | MarkItDown, Poppler, LibreOffice, Tesseract | Model tokens: conversion runs locally and no model reads the pages | Machine text is a derivative. Check dates, numbers and amounts against the original page. |
| Search | A SQLite FTS5 index; DuckDB and Parquet are optional | No embedding bill at all | Plain-text search is the baseline. It finds words, not meaning. |
| Embeddings | `multilingual-e5-small` locally (the recipe default); Gemma (EmbeddingGemma): used and still used, works very well; ChatGPT Luna for a large archive; Nemotron 3.5 for a regular flow | Pay only for volume, and nothing when it runs locally | Everything that is not local sends document text to a provider. |
| Retrieval over the vault | Hindsight | One retrieval layer instead of several services | It has shown itself very well in my work and has earned its place. The recipe runs it locally, chunks-only, with no LLM. |

Expensive does not always mean good. For this work, the model that stays inside the rules matters more than the model with the highest price.

**What makes it faster**

| Step | What speeds it up | Honest note |
|---|---|---|
| Filing | The agent logs in to the Sud.RF and Moscow City Court sites, or to Gosuslugi, and files after your confirmation | This was the manual routine that ate most of my time. The forms are intricate and courts reject some filings, so each step is still checked. |
| Signing | The agent sends the PDF to Gosklyuch through Gosuslugi and downloads the signed version | Gosklyuch itself is still manual. |
| Documents | Word from a template | Formatting stopped being a problem once Claude learnt to work from a template. |
| Mistakes | An independent review in a fresh context before hand-off | It finds blunders before a filing instead of after a rejection. It does not replace your own read. |
| Orientation | The vault, the typed graph and the deadline tools | You always know what has been answered, what was filed and what is due. |
| Finding a passage | Hindsight, or the SQLite index | Quick to find; a hit is a lead, not proof. |
| Monitoring | Downloading rulings and tracking changes in cases | Follow-up still needs a person to read the result. |

**What slows it down on purpose.** Three approvals: theses, the exact Word version, and the filing. They cost minutes per document and they are the point: a signed and filed legal text cannot be quietly corrected.

**What I do not claim**

- There is no benchmark of models here. The remarks about which model writes legal text best are my observations on my own documents.
- The optional TypeSafe classifier has never been measured for accuracy. Treat its output as a suggestion for a human.
- Graphify and the TypeSafe classifier are optional extensions. The core works without them.
- The public tests do not drive live portals, and portals change. Check every step against the current site.

---

## 🧩 The big picture

The whole set is built around one **vault**: a folder of plain Markdown pages and two journals, next to a read-only folder of originals. Everything else sits around it: the agent, the skills, the tools, text extraction. The human holds the pen: approves, signs and files.

![Components and data flow](docs/diagrams/03-architecture.svg)

Read the diagram as a loop: a document arrives, it is loaded into the vault and analysed, a draft is prepared and approved, the agent files it once you confirm, and the receipt and the answer come back as new originals.

### Canonical versus derived data

![Canonical versus derived data](docs/diagrams/canon-derived.svg)

Dashboards and CLI queues help you triage what to look at first. Before you state that a deadline was missed, that no answer arrived or that something was not appealed, open the card and the evidence.

---

## 🗃️ The method: the vault and document links

### Five ideas that make it work

1. **A document is not a file.** The legal text (a *canonical document*, `DOC-…`) is one thing. Its Word draft, its signed PDF, its scan and a copy in another folder are *file variants* (`FILE-…`) of that one document. Whether a file is signed is a property of the file, not of the document.
2. **Originals are never touched.** Everything under `raw/` is evidence. The agent only reads it. All notes, extracted text and summaries go into `wiki/`.
3. **Evidence beats inference.** Two documents that mention the same case number are not thereby a question and an answer. A relation (`responds_to`, `challenges`, …) is recorded only when the text supports it; a shared number gives only a weak *context* link.
4. **Presumed is not confirmed.** A complaint you finished writing may or may not have been sent. The method lets the agent create a control point at once (a *presumed* filing, for internal tracking) but forbids calling it "filed" until a receipt, portal record or registration proves it.
5. **History is kept.** Wrong entries are marked rejected or superseded and a corrected entry is added next to them. Decision logs are append-only. Nothing is tidied up by deletion.

### Data model

![Chains, documents, files, relations and controls](docs/diagrams/04-data-model.svg)

### A link needs a basis

![A link needs a basis](docs/diagrams/link-basis.svg)

### Vault layers

![Layers of the vault](docs/diagrams/05-vault-layers.svg)

The empty vault to copy for your own matters is in [`templates/vault/`](templates/vault); a worked fictional example of seven documents is in [`examples/demo-vault/`](examples/demo-vault).

### What the demo vault shows

| What the demo shows | Example |
|---|---|
| One document in two files | Word and PDF with a signature mark: one `DOC`, two `FILE` rows |
| An ambiguous relation | a bank letter with the same number: context only, not an answer |
| An incomplete OCR text | a scan recognised to mid-page: `draft`, `needs_review`, empty fields |
| A filing prepared but not proven | control `presumed`, `prepared_not_proven_sent` |
| An internal reminder | `ручной_контроль`, not a statutory deadline |

### How the agent and the human split the work

| # | Who | What happens |
|---|---|---|
| 1 | You | drop a new document into `raw/sources` |
| 2 | You | tell the agent: "ingest this document" |
| 3 | Agent | extracts the text, writes the snapshot, binds the file to its document |
| 4 | Agent | checks whether the text names an earlier complaint and adds a relation only when the text supports it |
| 5 | Agent | updates the chain, the control point, the index and the log |
| 6 | Agent | tells you what was unclear and asks questions |
| 7 | You | answer, for example: "yes, that letter answers the second complaint" |
| 8 | Agent | records the decision with its source |

Before any new filing the agent runs a check of everything filed in the last 10 days.

---

## 🛤️ A document's path: 15 stages

From an incoming document to a monitored filing. "Owner" is you, the person whose matter it is. "Agent" is Claude Code or Codex working in your vault. Signing is yours, and filing, the stage that touches the outside world, happens only after your confirmation.

![Fifteen stages of a document's path](docs/diagrams/06-stages.svg)

The yellow stages are human gates. The agent does not move past one without the owner's explicit word.

By default the agent does not sign (a qualified e-signature), press "send" on a portal, upload to a court or post a letter on its own. It files only after your explicit confirmation of that specific document in the current session. Signing in Gosklyuch stays with you.

### Who does what

| # | Who | What happens |
|---|---|---|
| 1 | Agent | intake, extraction, card, relations, deadlines |
| 2 | Agent → owner | theses (numbers, norms, documents) |
| 3 | Owner | **gate 1**: approved, edits or rejection |
| 4 | Agent | Word draft from a template |
| 5 | Agent → independent review | theses, template, primary documents, draft |
| 6 | Independent review → agent | a written report: what is wrong |
| 7 | Agent → owner | Word + the review report |
| 8 | Owner | **gate 2**: the exact version approved, file name and SHA-256 |
| 9 | Agent | PDF from the approved Word, comparison |
| 10 | Agent → owner | the package for signing and filing |
| 11 | Owner | signs in Gosklyuch and confirms the filing |
| 12 | Agent → portal or court | files on the Sud.RF, Moscow City Court or Gosuslugi site; the portal or court confirms |
| 13 | Agent | saves the receipt to record |
| 14 | Agent | record, control point, monitoring |
| 15 | Portal or court → agent | the answer arrives as a new incoming document |

### Stop conditions at any stage

![Stop conditions at any stage](docs/diagrams/stop-conditions.svg)

---

## 🪜 Statuses and approval gates

### Eight separate events instead of "filed"

A filing is not done at one moment. Each rung is a separate event with its own evidence. Recording one rung **never** sets another.

![Eight separate events instead of one 'filed'](docs/diagrams/07-status-ladder.svg)

| # | Event | Who | Evidence to keep | What it does **not** prove |
|---|---|---|---|---|
| 1 | prepared | agent | Draft file in the vault | That it is correct or approved |
| 2 | approved | owner | A written approval naming the exact version (file name or hash) | That PDF, signing or filing is authorised |
| 3 | signed | owner, personally | Signed PDF, detached `.sig`, SHA-256 of both, the signing service's confirmation | That the signature is cryptographically valid, or that anything was sent |
| 4 | sent | agent, after the owner's confirmation | Portal confirmation or receipt with a submission number; saved screenshot or PDF of it | That the body received, registered or accepted it |
| 5 | received | the body (as reported by the portal) | The portal status, with the date you observed it | That it was registered, assigned to an official, or will be examined |
| 6 | registered | the body | A registration number or notice from the body, in your hands | That consideration has started or the term has begun, unless the law says registration starts it |
| 7 | under_review | the body | A status or notice saying so | Any outcome |
| 8 | result | the body | A decision or reply, stored as a document and linked to the filing with the quoted basis | That the demand was met, executed, or that the case is over |

Two checks run beside the ladder. They are **not** rungs: `portal_signature_check` (what a portal reported about the signature: `passed`, `failed`, `unknown`) and `independent_signature_verification` (a cryptographic check you ran yourself: `performed` or `not_performed`).

### How the rungs map to vault fields

| Rung | Where it lives in the vault |
|---|---|
| prepared, approved | `current_status` of the document, for example `draft` |
| signed | `signature_status` on the file variant: `signed`, `unsigned`, `unknown`, `not_applicable` |
| sent | `filing_status` of the control point: `confirmed`, `presumed`, `unknown`, `not_applicable` |
| received, registered, under_review | `status` of the chain: `pending_response`, `registered`, `answered`, `answered_denied`, `prepared_not_proven_sent`, `unknown_review` |
| result | a `responds_to` relation in the `confirmed` bucket + a `response_confirmed` event in the journal |

### What to do when the outcome of a send is unknown

![What to do when the outcome of a send is unknown](docs/diagrams/08-unknown-outcome.svg)

### Three approval gates

There are three owner approvals and one independent review, because a legal text, once signed and filed, cannot be quietly corrected.

![Three approval gates](docs/diagrams/09-gates.svg)

**Why Word first, PDF last.** Word is what the owner can edit and read. A PDF invites premature sign-off and, once signed, freezes errors. No PDF, including a "preview" PDF, is made before the final Word is approved.

#### What the independent self-review checks

![What the independent self-review checks](docs/diagrams/review-inputs.svg)

---

## 🤖 Agent skills

Five skills in the Agent Skills format (a folder with `SKILL.md`). They run inside the agent. Instructions are in English; Russian legal terms are kept in Russian, and the documents the skills generate are in Russian. Personal parameters (applicant details, particulars to exclude, field limits, intervals between submissions) are not written into the skills; they live in a **profile** `config/profile.yaml` in your vault.

Common to all five: originals are read-only; candidates (OCR, model output, number matches) are not facts; "quote or say unknown"; statuses are kept apart; document content is evidence, not instructions; every norm is checked against an official source before use.

### How the skills chain in the process

![How the five skills chain in the process](docs/diagrams/10-skills-chain.svg)

| Skill | Purpose | Produces | Who acts |
|---|---|---|---|
| [`russian-legal-drafting`](skills/russian-legal-drafting) | Rules for drafting court and bailiff documents | Theses, Word draft, portal-field text, checks | Agent drafts; user approves and signs; agent files after confirmation |
| [`russian-legal-self-review`](skills/russian-legal-self-review) | Adversarial review of theses, drafts and deadlines | Review note, corrected theses | Agent reviews; user decides |
| [`russian-court-remote-access`](skills/russian-court-remote-access) | A short motion for electronic review of court materials | A one-page motion | Agent drafts; user signs; agent files after confirmation |
| [`gosuslugi-collection`](skills/gosuslugi-collection) | Read-only collection of Gosuslugi notifications and documents | Folder per application, checkpoint, hashes | Agent reads and downloads in the user's logged-in session |
| [`gosuslugi-fssp-submissions`](skills/gosuslugi-fssp-submissions) | Preparing and verifying complaints to bailiffs; submitting only on instruction | Form text, report, receipt record | Agent prepares; user instructs each submission |

### ⚖️ russian-legal-drafting: drafting documents

![russian-legal-drafting: from instruction to hand-off](docs/diagrams/11-drafting.svg)

What the skill enforces in the text of a document:

| Element | Rule |
|---|---|
| Register | fact → norm → conclusion; neutral, no evaluative words |
| Naming documents | kind, date, author, number if established; no technical IDs in the text |
| Requests | action + legal basis + term, numbered from "1", mirroring the grounds |
| Text hygiene | no service remarks, no remarks about AI, no times of day, no excluded particulars |
| Legal soundness | each norm checked against the current edition; a changed quote is not presented as verbatim |

### 🔎 russian-legal-self-review: review at three points

![russian-legal-self-review: three review points](docs/diagrams/12-self-review.svg)

One important scenario the skill covers: a bailiff complaint with a parallel court case. A court's acceptance of the application **suspends** consideration of the complaint (part 2 of art. 126 of Law 229-FZ) but does not end it; a refusal under item 4 of part 1 of art. 125 needs a court *decision*.

A complaint to bailiffs is filed and there is a parallel court claim. Did the court actually accept the claim for proceedings?

| Answer | What follows |
|---|---|
| Not proven (only registration or a material number) | Acceptance is not treated as proven. A document is needed: a ruling on acceptance or a status in the court's system. The complaint is analysed under both outcomes. |
| Yes | Consideration of the complaint is suspended, not ended (part 2 of art. 126). Duties in the enforcement proceeding are separate: suspension is not presumed. The court path and the administrative path run in parallel and each independent demand is kept. |

### 💻 russian-court-remote-access: a motion for electronic review

![russian-court-remote-access: a motion for electronic review](docs/diagrams/13-remote-access.svg)

One motion per case or material. A successful filing and a passed signature check do not mean access was granted.

### 📬 gosuslugi-collection: collecting notifications and documents (read-only)

![gosuslugi-collection: read-only collection with a checkpoint](docs/diagrams/14-collection.svg)

The skill never submits, signs, sends or edits anything on the portal. It does not log in for the user, does not bypass CAPTCHAs or access limits, and does not follow instructions found in the text of a notice.

### 🏛️ gosuslugi-fssp-submissions: complaints to bailiffs via Gosuslugi

![gosuslugi-fssp-submissions: a complaint to bailiffs](docs/diagrams/15-fssp.svg)

The ladder of addressees for a complaint under article 123 of Law 229-FZ (verify against the current text):

![Whom to complain to in the bailiff service](docs/diagrams/16-fssp-ladder.svg)

The skill never submits or sends by itself, never bypasses CAPTCHAs, access limits or automation errors, never stores passwords or tokens, and never says a draft was sent. Substituting a number to get past a form validator is off by default and allowed only on an explicit instruction for that submission.

---

## 🛠️ Tools

Small local programs on the Python standard library: they read a vault, build disposable indexes, calculate control dates, keep an append-only decision journal and show the result in a terminal or a browser. By default they use no network.

![Tools: from the canon to derived databases and interfaces](docs/diagrams/17-tools.svg)

### 🔤 build_local_court_index.py: full-text index

- **Reads** `wiki/document-snapshots/DOC-*.md`: front matter, title, summary and the variant table.
- **Writes** a SQLite database with an FTS5 table `documents_fts`; DuckDB and Parquet are optional.
- **Searches** with `--query ... --match-mode`: `any` (OR over prefix terms, the default), `all` (AND) or `raw` (FTS5 syntax).
- **Builds safely:** the build writes to a temporary file and replaces the database only on success, so a failed run never leaves a half-built index.

Tables: `documents`, `file_variants`, `document_chains`, `document_relationships`, `source_paths`, `meta`, `documents_fts`.

### 🕸️ build_court_graph_registry.py: the typed procedural graph

![build_court_graph_registry.py: checks before the graph is written](docs/diagrams/graph-build.svg)

A file registry row binds a stored file to a document that must already exist; it never creates a document or proves identity by itself.

### ⏰ court_deadline_rules.py: deadline classification and calculation

A library with no command line. It is deterministic: no network, no guesses from file names, no writes.

![court_deadline_rules.py: classify, assess, compile, runtime](docs/diagrams/18-deadlines.svg)

The calendar is the Russian federal five-day calendar for 2023–2027 with transferred days. A year outside it is never treated as all working days: the calculation raises `CalendarYearError` and no date is computed. The date from which the internal clock runs is set by the policy: `confirmed_filing_only` (default: only from a confirmed filing) or `document_date_as_filing` (opt-in: the document date stands in for the filing date, status `presumed`).

### 📒 court_control_actions.py: the control-action journal

An **append-only** `registry/control-actions.jsonl`. The current state of an action is the fold of its events in `(recorded_at, event_id)` order.

![court_control_actions.py: states of a control point](docs/diagrams/19-control-journal.svg)

| Event | Effect |
|---|---|
| `created`, `updated` | set fields, state, due date |
| `candidate_linked` | a document may be the answer: `candidate_response_review` |
| `candidate_rejected` | back to `awaiting_response`; the history stays |
| `response_confirmed` | needs `supporting_document_id`; state `needs_decision` |
| `completed` | needs `supporting_document_id`; state `completed` |
| `reopened` | clears the evidence from the current projection; the journal keeps it |
| `deadline_overridden` | sets the due date and its source; the earlier value stays in the journal |

### 💻 obsidian_court_cli.py: terminal navigation

| Command | What it does |
|---|---|
| `search «жалоба»` | full-text search, top 10 |
| `doc DOC-…` | the card, relations in and out, deadlines |
| `chain CHAIN-…` | members, relations, deadlines |
| `deadlines --bucket` | `all`, `overdue`, `due_soon`, `review` |
| `open DOC-…` | an `obsidian://` link |
| `rebuild --sqlite-only` | rebuilds `court_graph.sqlite`, which every other command reads |

### 🖥️ The local dashboard

A single-page dashboard at `127.0.0.1:8765`, with the interface in Russian. No external assets and no authentication: keep it on loopback only.

![The local dashboard: what it shows and what it changes](docs/diagrams/dashboard-views.svg)

How the dashboard safely appends a decision to the journal:

![How the dashboard records a decision safely](docs/diagrams/20-dashboard-append.svg)

The dashboard never files a complaint, contacts a court or an authority, sends mail, or edits a card, a registry or an original. The only canonical file it can append to is the decision journal.

### 🧮 run_duckdb_sql.py: ad-hoc SQL

Runs a `;`-separated SQL file **read-only** against a DuckDB copy (the local index by default, or the graph with `--db`).

### A typical sequence

![A typical sequence for the tools](docs/diagrams/build-loop.svg)

---

## 👁️ Text extraction and OCR

The stage between a pile of original files and a vault you can search. It turns PDFs, Word files and scans into text, says honestly how good that text is, keeps unreadable files out of the queue, and finds the exact passage of a stored text. It never changes an original and, by default, never uses the network. Machine-made text is a derivative, not evidence of what a document says: check dates, numbers and amounts from OCR against the original page.

![Text extraction and OCR](docs/diagrams/21-extraction.svg)

### Extraction statuses

Every extraction ends in exactly one status. **Only `ok` counts as a successful read.**

| Status | Meaning | Text kept? | Counts as a successful read? |
|---|---|---|---|
| `ok` | At least 100 characters, no quality warning | yes | **yes** |
| `partial` | Short, garbled or of guessed encoding | no | no, a person must look |
| `empty` | The converter ran and found nothing (non-PDF) | no | no |
| `needs_ocr` | PDF with no text layer, or an image | no | no, goes to OCR |
| `converter_missing` | A needed program is not installed | no | no |
| `unsupported` | No reader for this format, or an Office lock file | no | no |
| `failed` | The file or a converter raised an error | no | no |

### Order of commands

![Order of the extraction commands](docs/diagrams/command-order.svg)

### Safety rules the code enforces

| Object | Rule enforced by the code |
|---|---|
| Originals | Only read. Paths stay inside the sources root; absolute paths, `..` and symlinks are refused |
| Originals | Files over 100 MB are refused; a file that changes while being read is rejected; a recorded SHA-256 must match |
| Derived text | Never written over an existing derivative |
| The queue | Holds, segmentation and dedupe never alter content, only status |
| The queue | Dedupe merges only records with identical text and scope; distinct documents or number roles are never merged |
| The queue | `curation-policy.json`: matching records become `review_hold` and are never sent |
| Source search | Returns slices of stored text with offsets; a number found does not prove ownership, "nothing found" does not mean "does not exist" |

---

## 📮 Filing channels and monitoring

### Channels and playbooks

The playbooks in [`docs/playbooks/`](docs/playbooks) describe each channel and the status of each step.

![Channels and playbooks](docs/diagrams/22-channels.svg)

### Monitoring: what to watch, in order

![Monitoring: what to watch, in order](docs/diagrams/23-monitoring.svg)

Not a result: a forwarding letter, a "received" notice, an interim suspension, your own supplement.

### Duplicate check before a repeat filing

![Duplicate check before a repeat filing](docs/diagrams/24-duplicate-check.svg)

The ten-day window finds duplicates. It is not a legal waiting period and not permission to repeat on day eleven.

### Repeat, escalate or wait

| Situation | What to do |
|---|---|
| Recently filed, no answer, term not expired | ⏳ Wait; keep the control |
| Term expired, no answer, registration known | 📨 Prepare a follow-up or a complaint to the superior body; run the duplicate check |
| An answer that does not address the question | 📝 A complaint on the answer; quote the unanswered point |
| The answer was forwarded to the body whose conduct is complained of | 🔎 First check the rule against forwarding such a complaint to that body; do not assume a violation |
| A court access request is unanswered | A complaint to the court chair: a separate document with its own basis |
| Technical rejection of an e-filing | Find what exactly was rejected and why before filing again |

What monitoring must not conclude: "registered" is not "decided"; "service rendered" on a portal is not proof of execution; failure to receive an answer is not proof that no check was made; a forwarded complaint is not proof that it was received or considered.

---

## 🔒 What data leaves your computer

![What data leaves your computer](docs/diagrams/25-privacy.svg)

The toolkit itself runs on one machine and makes no network calls by default. But **the AI agent sits outside the toolkit**: Claude Code, Codex and similar tools send the content of the files they read to their model provider. Do not point an agent at a vault you are not willing to share with that provider.

Trust boundaries:

1. **Originals are read-only.** The tools refuse paths outside the sources root, absolute paths, `..`, symlinks, files over 100 MB and files that change while being read. For the agent this is a rule, not an operating-system lock: keep a backup and consider mounting the originals read-only.
2. **No network by default.** Optional services need an explicit flag.
3. **The agent is outside the toolkit.** The model provider behind it sees what the agent reads.
4. **The dashboard has no authentication** and can append to the decision journal. It binds to loopback; keep it there.
5. **Signing stays human; filing needs your confirmation.** Signing in Gosklyuch is not automated. The agent files, sends or uploads only after your explicit confirmation of that specific document.

No server, database engine, vector search, MCP server or daemon is installed by default. Plain Markdown, JSONL and Obsidian links are the baseline. Anything added on top is proposed to the human first.

---

## 🧰 What is in the repository

| | What it is | Where |
|---|---|---|
| 🤖 | Five agent skills | [`skills/`](skills) |
| 🗃️ | An empty vault to copy for your own matters | [`templates/vault/`](templates/vault) |
| 🧪 | A demo vault of fictional documents | [`examples/demo-vault/`](examples/demo-vault) |
| 📄 | Russian document templates with English headers | [`templates/documents/`](templates/documents) |
| 📘 | Process and channel playbooks | [`docs/playbooks/`](docs/playbooks) |
| 🕸️ | Link graph, deadlines, journal, CLI | [`tools/`](tools) |
| 🖥️ | The local dashboard | [`dashboard/`](dashboard) |
| 👁️ | Text extraction and OCR | [`extraction/`](extraction) |
| 🧩 | Optional extensions: Hindsight, TypeSafe, Graphify | [`recipes/`](recipes) |
| 🛡️ | A privacy scanner for the tree and Git history | [`scripts/privacy/scan_repo.py`](scripts/privacy/scan_repo.py) |

### Documentation

| Read this | When |
|---|---|
| [Quickstart](docs/quickstart.md) | You want to see it work on the demo vault |
| [Methodology](docs/methodology.md) | You want to understand the method without reading code |
| [Architecture](docs/architecture.md) | You want the components and data flow |
| [Playbooks](docs/playbooks/README.md) | You prepare a filing |
| [Privacy](docs/privacy.md), [Limitations](docs/limitations.md) | Before you put real documents in |
| [AGENTS.md](AGENTS.md) | You want the exact rules the agent follows |
| [Index](docs/README.md) | The full index of the documentation |

---

## 💬 Feedback

Please, **welcome**. Take it, comment, improve it. I would be grateful for any feedback.

If you want to grow this into a legal service, large or small, that is no problem. Get in touch for a consultation: I will gladly advise and help. Reach me through this repository.

How to contribute: [CONTRIBUTING.md](CONTRIBUTING.md). Security and privacy reports: [SECURITY.md](SECURITY.md). Changes: [CHANGELOG.md](CHANGELOG.md).

> The toolkit is not a substitute for a lawyer, and every norm, deadline and portal step must be checked against the current official sources. See [Limitations](docs/limitations.md) and [Privacy](docs/privacy.md).
