# Ходатайство о предоставлении отсрочки, рассрочки или об уменьшении размера госпошлины

> **English header**
> **Document:** motion filed together with a claim or complaint asking for a
> deferral, instalment plan or reduction of the state fee because of the
> applicant's financial position.
> **Anchors:** Налоговый кодекс РФ ст. 333.20 п. 2 (courts of general jurisdiction
> may exempt, reduce, defer or spread the fee by the payer's property position, on a
> written motion; the article was amended by Закон № 259-ФЗ of 08.08.2024, so check
> which edition applies to your filing date) and ст. 333.41 (special features of
> deferral and instalments). For arbitrazh courts and other bodies a different
> article applies. Last verified: 2026-11-29 (see
> [legal anchors](../../docs/playbooks/legal-anchors.md)).
> **Use when:** you cannot pay the full fee at filing and can document it. Always a
> **separate** document, signed and submitted with the claim. A motion filed
> **before** the claim or complaint may be returned without consideration; file it
> with or after the claim.
> **Channel:** court electronic submission with the claim
> ([playbook](../../docs/playbooks/channels/sudrf-gas-pravosudie.md)).
> **Format:** Word per [formatting.md](formatting.md). The reference motion used
> Roman headings I to V, centred, and a bank-details section. Keep that structure
> only if your court expects it.
> **Fields:** `{{COURT}}`, `{{APPLICANT}}`, `{{CLAIM_REF}}`, `{{FEE_AMOUNT}}`,
> `{{INCOME_AND_ASSETS_SUMMARY}}`, `{{BANK_DOCUMENTS}}`, `{{RELIEF_REQUESTED}}`,
> `{{DATE}}`.
> **Cautions:** the financial documents (bank statements, income certificates) are
> attachments **to this motion**, not to the claim. If the portal's upload area is
> shared, name them clearly. Do not include bank account numbers in a public
> sample. If the owner said "no financial attachments", the motion may refer to the
> evidence and to the court's procedure for obtaining it. Do not invent income.

---

{{COURT_NAME_AND_ADDRESS}}

Заявитель: {{APPLICANT}}
Адрес: {{APPLICANT_ADDRESS}}

Административное дело (иск): {{CLAIM_REF}}

**ХОДАТАЙСТВО**
**о {{RELIEF_NOUN_E_G_ПРЕДОСТАВЛЕНИИ_ОТСРОЧКИ_УПЛАТЫ_ГОСПОШЛИНЫ}}**

**I. Предмет ходатайства**

Одновременно с административным исковым заявлением {{CLAIM_SHORT_DESCRIPTION}} заявитель просит {{RELIEF_REQUESTED}} в размере {{FEE_AMOUNT}}.

**II. Имущественное положение заявителя**

{{INCOME_AND_ASSETS_SUMMARY_WITH_DATES_AND_SOURCES}}

**III. Обоснование**

{{NORM_BASED_REASONING}}

**IV. Реквизиты счетов**

{{BANK_DETAILS_AS_REQUIRED_BY_THE_COURT_FORM_OR_OMIT_IF_NOT_REQUIRED}}

**V. Просительная часть**

1. {{RELIEF_1}};
2. {{RELIEF_2_E_G_ПРИНЯТЬ_ИСК_К_ПРОИЗВОДСТВУ_БЕЗ_ПРЕДВАРИТЕЛЬНОЙ_УПЛАТЫ_ИЛИ_ОСТАВИТЬ_БЕЗ_ДВИЖЕНИЯ}}.

**Приложения:**

1. {{FINANCIAL_DOCUMENT_KIND_DATE_AUTHOR}}, {{PAGES}} л.

{{APPLICANT_FULL_NAME}}
{{DATE}}
