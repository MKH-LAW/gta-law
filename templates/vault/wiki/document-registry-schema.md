# Document Registry Schema

The field vocabulary in use in this vault. Add a value here when you introduce it,
so later sessions use the same words. Values are Russian where they name Russian
legal concepts; the tools match them literally.

## Identifiers

| Prefix | Meaning | Format |
|---|---|---|
| `DOC-` | canonical document (legal text or act) | `DOC-YYYY-NNNNNN` |
| `FILE-` | physical file variant | `FILE-YYYY-NNNNNN` |
| `REL-` | one directed relation assertion | `REL-YYYY-NNNNNN` |
| `CHAIN-` | procedural chain | `CHAIN-YYYY-NNNNNN` |
| `DL-` | control point (deadline) | `DL-YYYY-NNNNNN` |

## Values in use

| Field | Values |
|---|---|
| `document_kind` | `жалоба`, `ходатайство`, `заявление`, `запрос`, `иск`, `постановление`, `определение`, `ответ`, `уведомление`, `письмо`, `квитанция_или_подтверждение`, `технический_файл`, `скан_без_текстового_слоя` |
| `procedural_role` | `начальный_документ`, `исходящее_обращение`, `исходящий_документ`, `входящий_ответ`, `входящий_акт`, `входящий_судебный_акт`, `входящий_документ`, `приложение`, `подтверждение_подачи`, `подтверждение_получения`, `техническое_подтверждение`, `доказательство`, `контекстный_документ` |
| `semantic_role` | `complaint`, `fssp_subordination_complaint`, `petition`, `enforcement_act`, `substantive_response`, `non_substantive_response`, `registration_notice`, `filing_receipt`, `supporting_evidence`, `case_status` |
| `snapshot_status` | `draft`, `reviewed`, `source_reviewed`, `confirmed`, `partially_reviewed` |
| `confidence` | `confirmed`, `primary_source_reviewed`, `auto_extracted_needs_review`, `requires_visual_review_no_text_layer` |
| variant `signature_status` | `signed`, `unsigned`, `unknown`, `not_applicable` |
| `filing_status` | `confirmed`, `presumed`, `not_applicable`, `unknown` |
| relation type (direct) | `responds_to`, `challenges`, `cancels`, `appeals_or_challenges`, `addresses_act`, `appeal_determination_on`, `appeals`, `requests_action`, `follows_up`, `filing_receipt_for` (a receipt or confirmation points to the filing it proves; the demo vault uses it). The dashboard and the deadline rules read `responds_to` (and the aliases `response_to`, `answers`, `substantive_response`) as an answer; `challenges`, `appeals_or_challenges`, `appeals`, `requests_action`, `follows_up` as a reaction. A relation with bucket `rejected_false_positive` is never counted |
| relation type (context) | `references`, `enforcement_context`, `context_link` |
| relation review bucket | `confirmed`, `candidate_review`, `needs_source_review`, `rejected_false_positive` |
| chain status | `pending_response`, `answered`, `answered_denied`, `registered`, `prepared_not_proven_sent`, `unknown_review` |
