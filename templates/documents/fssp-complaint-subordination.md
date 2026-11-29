# Жалоба в порядке подчинённости (ФССП)

> **English header**
> **Document:** complaint to the higher official of the bailiff service against a
> decision, action or omission of a bailiff (Закон № 229-ФЗ, ст. 121 to 127: right
> to challenge, ten-day term, filing, form and content, grounds for refusal,
> consideration term, decision). Last verified: 2026-11-29 (see
> [legal anchors](../../docs/playbooks/legal-anchors.md)).
> **Use when:** a bailiff issued a decision, performed an action or failed to act
> in an enforcement proceeding, and you want the higher official to review it. The
> choice between this and a court claim, or both in parallel, is yours; a parallel
> court case does not by itself forbid the complaint, but check whether the court
> actually accepted the claim and what the subject is.
> **Channel:** typed into the Госуслуги form for appeals to the bailiff service
> (see [playbook](../../docs/playbooks/channels/fssp-gosuslugi.md)), or a Word file
> if the channel takes an upload.
> **Two modes.**
> *Form mode:* the text goes into one form field. Use only sections 1 to 5. No
> letterhead, greeting, title or attachment list. Applicant, addressee and
> attachments are separate form fields. Obey the live field limit and permitted
> characters (check with a script; see
> [owner examples](../../docs/playbooks/owner-examples.md#form-field-text-limits-and-punctuation)).
> *Word mode:* add the letterhead, title, attachments list and closing; format with
> [formatting.md](formatting.md).
> **Fields:** `{{SUPERIOR_OFFICIAL_AND_BODY}}`, `{{APPLICANT_NAME_AND_STATUS}}`,
> `{{BAILIFF_FULL_NAME}}`, `{{OSP_NAME}}`, `{{IP_NUMBER}}`, `{{ACT_KIND}}`,
> `{{ACT_DATE}}`, `{{ACT_NUMBER_CLAUSE}}` (for example ", № 123"; empty if the act has no number), `{{DATE_RECEIVED}}`,
> `{{FACTS}}`, `{{NORMS}}`, `{{DEMANDS}}`, `{{ATTACHMENTS}}`, `{{DATE}}`.
> **Cautions:** name the specific official whose conduct is challenged; do not
> complain about an abstract department. Distinguish "not received", "not sent" and
> "does not exist". Do not state a time of day. Do not copy a decision's number into
> the form field in modified form unless you have deliberately adopted that
> practice (see owner examples) and attached the act.

---

*(Word mode: шапка)*

{{SUPERIOR_OFFICIAL_AND_BODY}}
{{BODY_ADDRESS}}

Заявитель: {{APPLICANT_NAME_AND_STATUS}} по исполнительному производству № {{IP_NUMBER}}
{{APPLICANT_ADDRESS_FOR_CORRESPONDENCE}}

**ЖАЛОБА**
**в порядке подчинённости на {{ACT_KIND_GENITIVE}} судебного пристава-исполнителя**

**1. Предмет жалобы**

{{ACT_KIND}} от {{ACT_DATE}}{{ACT_NUMBER_CLAUSE}}, вынесенное (совершённое, допущенное) судебным приставом-исполнителем {{BAILIFF_FULL_NAME}} {{OSP_NAME}} по исполнительному производству № {{IP_NUMBER}}, нарушает {{RIGHT_OR_DUTY_IN_ONE_PHRASE}}.

**2. Срок обжалования**

Копия {{ACT_KIND_GENITIVE}} получена {{DATE_RECEIVED}}. Жалоба подана в срок, установленный {{NORM_ON_TERM}}.

*(Если срок пропущен или дата получения не установлена, не утверждать соблюдение срока. Сообщить владельцу и согласовать ход.)*

**3. Обстоятельства**

{{CHRONOLOGY}}

*(Только подтверждённые факты с реквизитами: дата, номер, орган, должностное лицо. При неполучении запрошенных материалов: запрос от {{REQUEST_DATE}} № {{REQUEST_NUMBER}}; ответ или его отсутствие; перечень неполученных документов.)*

**4. Обоснование**

{{FACT_TO_NORM_TO_CONCLUSION}}

*(Каждое утверждение: факт, норма с полным реквизитом акта, правовой вывод. Ключевые нормы цитировать дословно, остальные излагать точно. Оспаривая исправление чужого акта, указать содержание исходного акта, характер ошибки, акт исправления, его автора и процедуру.)*

**5. Требования**

На основании изложенного и руководствуясь {{NORMS}}, прошу:

1. {{DEMAND_1_ACTION_WITH_BASIS_AND_TERM}};
2. {{DEMAND_2}};
3. направить копию решения по жалобе {{WHERE_AND_HOW}}.

*(Word mode: приложения и закрытие)*

**Приложения:**

1. {{ATTACHMENT_1_KIND_DATE_AUTHOR_NUMBER}}, {{PAGES}} л.
2. {{ATTACHMENT_2}}

{{APPLICANT_FULL_NAME}}
{{DATE}}
