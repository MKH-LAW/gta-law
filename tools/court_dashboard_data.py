#!/usr/bin/env python3
"""Read-only data helpers for the local dashboard and CLI."""

from __future__ import annotations

import datetime as dt
import html
import json
import re
import sqlite3
from pathlib import Path
from typing import Any
from urllib.parse import quote
import court_deadline_rules as deadline_rules
import vault_config


DEFAULT_GRAPH_DB = vault_config.derived_dir() / "court-graph/sqlite/court_graph.sqlite"


# accounting_date/document_date hold either an ISO date or free-text placeholders
# ("не указана в читаемом тексте", "not_indicated", "not_applicable", ...). Under
# SQLite's default BINARY collation those placeholders sort ABOVE any digit-led
# date string, so a plain "ORDER BY accounting_date DESC" pushes every dateless
# document to the very top of the list. DATE_SORT_KEY resolves to a real ISO date
# when either field has one, else NULL, so dateless rows can be sorted last
# regardless of direction via "(DATE_SORT_KEY IS NULL), DATE_SORT_KEY DESC".
def date_sort_key(prefix: str = "") -> str:
    p = f"{prefix}." if prefix else ""
    return f"""(
    CASE
        WHEN {p}accounting_date GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]' THEN {p}accounting_date
        WHEN {p}document_date GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]' THEN {p}document_date
        ELSE NULL
    END
)"""


DATE_SORT_KEY = date_sort_key()
ACTIVE_DEADLINE_STATUSES = {
    "awaiting_response",
    "planned",
    "overdue",
    "pending",
    "needs_review",
    "manual_review",
}
ACTION_BUCKETS = ("requires_action", "awaiting_response", "review", "completed")
WORK_CATEGORIES = (
    ('overdue_control', 'Просрочен контроль', 'Истёк подтверждённый внешний срок или внутренний срок по политике', True),
    ('specific_action', 'Нужно конкретное действие', 'Есть определённый следующий шаг и документ-основание', True),
    ('verify_candidate', 'Сверить кандидат ответа', 'Есть возможный ответ; его ещё не подтвердили', True),
    ('awaiting_response', 'Ожидаем ответа', 'Контроль активен; дата ещё не прошла', False),
    ('needs_data', 'Не хватает данных', 'Нельзя определить следующий шаг или надёжно рассчитать дату', False),
    ('completed', 'Завершено', 'Завершена карточка контроля, не дело', False),
)


def classify_work_action(action, today):
    """One work category, with evidence/quality flags independent of priority."""
    calculations = action.get('calculations', [])
    active = [a for a in calculations if a.get('status') not in {'resolved', 'superseded', 'suspended'}]
    eligible = [a for a in active if a.get('control_deadline_basis') in {'external_rule', 'internal_fallback'} and parse_date(a.get('due_date'))]
    overdue = [a for a in eligible if parse_date(a['due_date']) < today]
    candidate_ids = sorted({i for a in active for i in a.get('response_candidate_ids', [])})
    candidate = bool(action.get('candidate_document_id') or candidate_ids or any(a.get('response_candidate') for a in active)) and not action.get('supporting_document_id')
    action['has_response_candidate'] = bool(candidate)
    action['response_candidate_ids'] = candidate_ids
    state = action.get('state')
    evidence = bool(action.get('supporting_document_id'))
    explicit_step = action.get('action_type') in {'cure_defects', 'cure_deficiencies', 'file_appeal', 'submit_document', 'prepare_document', 'appeal', 'file_complaint'}
    if state in {'completed', 'closed', 'cancelled', 'canceled'}:
        category, reason, step = 'completed', 'Завершение или отмена контроля зафиксированы', 'Действие не требуется; при новых обстоятельствах возобновить контроль'
    elif overdue:
        category, reason, step = 'overdue_control', 'Контрольная дата прошла; итоговый ответ не подтверждён', 'Сверить ответ и определить дальнейшее обращение'
        if candidate:
            step = 'Сначала сверить найденный кандидат ответа; до подтверждения просрочка сохраняется'
    elif evidence and state in {'needs_decision', 'response_received'}:
        category, reason, step = 'specific_action', 'Получен подтверждённый ответ; решение по нему ещё не принято', 'Оценить результат ответа и выбрать: дальнейшее действие или завершение контроля'
    elif explicit_step and action.get('basis_document_ids') and state not in {'awaiting_response', 'needs_review', 'completed'}:
        category, reason, step = 'specific_action', 'В карточке указан конкретный шаг с документом-основанием', ACTION_TYPE_LABELS.get(action['action_type'], action.get('title') or 'Проверить указанное действие')
    elif candidate:
        category, reason, step = 'verify_candidate', 'Связь с возможным ответом ещё не подтверждена', 'Сопоставить обращение и кандидат ответа; подтвердить или отклонить связь'
    elif eligible and len(eligible) == len(active):
        category, reason, step = 'awaiting_response', 'Контрольная дата ещё не прошла', 'Ожидать ответ до указанной даты; проверить поступившие документы'
    else:
        category, reason, step = 'needs_data', 'Нет достаточных данных для активного контроля', 'Проверить исходную дату, основание срока и состояние контроля'
        if state in {'needs_decision', 'response_received'} and not evidence:
            reason, step = 'Есть историческая отметка об ответе без подтверждающего документа', 'Найти документ-ответ и подтвердить его связь; не считать отметку завершением'
        elif any(a.get('suspended') for a in calculations):
            reason, step = 'Контроль приостановлен по документу; дата возобновления не определена', 'Проверить событие возобновления контроля'
        elif any(a.get('identity_ambiguous') for a in calculations):
            reason, step = 'К одному контролю привязано несколько исходящих документов без общего начала срока', 'Разделить обязательства или подтвердить общий предмет и начальное событие'
        elif any(a.get('source_date_status') == 'missing' for a in calculations):
            reason, step = 'Не указана собственная дата документа', 'Найти дату в оригинале или подтверждение подачи; не брать дату упомянутого акта'
        elif any(a.get('source_date_review_required') for a in calculations):
            reason, step = 'Исходная дата требует проверки по собственному документу', 'Отделить дату документа от дат законов, предыдущих актов и приложений'
    index = next(i for i, row in enumerate(WORK_CATEGORIES) if row[0] == category)
    action.update(work_category=category, work_category_label=WORK_CATEGORIES[index][1],
                  work_reason=reason, next_action=step, severity=index,
                  queue_bucket='requires_action' if index < 3 else 'review' if category == 'needs_data' else category)
    # Stable compatibility values for older consumers; not another classifier.
    action['display_state'] = {'overdue_control': 'control_overdue', 'specific_action': 'needs_decision',
        'verify_candidate': 'candidate_response_review', 'needs_data': 'needs_review'}.get(category, category)
    action['action_reason'] = {'specific_action': 'assess_confirmed_response' if evidence else 'perform_specific_action', 'verify_candidate': 'verify_candidate_response',
        'needs_data': 'verify_response_status' if state in {'needs_decision', 'response_received'} else 'verify_control_data'}.get(category, category)
    return action


def work_queue(actions):
    return {'version': 1, 'total': len(actions),
            'requires_action': sum(a['work_category'] in {c[0] for c in WORK_CATEGORIES[:3]} for a in actions),
            'categories': [dict(id=key, label=label, hint=hint, requires_action=requires,
                                count=sum(a['work_category'] == key for a in actions))
                           for key, label, hint, requires in WORK_CATEGORIES]}


def deadline_view(deadlines, actions):
    """Informational deadline filters; category counts remain action counts."""
    groups = {name: [] for name in ('all', 'filed', 'waiting', 'elapsed', 'soon', 'unverified', 'missingDates', 'sourceDateReview', 'calendarReview', 'missingRules', 'automatic', 'candidates', 'responses', 'review')}
    by_deadline = {}
    for action in actions:
        for deadline_id in action.get('deadline_ids', []):
            by_deadline.setdefault(deadline_id, []).append(action)
    for d in deadlines['all']:
        a = d.get('calculation', {})
        linked = by_deadline.get(d['deadline_id'], [])
        filed = d.get('filing_status') in {'confirmed', 'presumed'}
        response = any(x.get('supporting_document_id') and x.get('state') in {'needs_decision', 'response_received'} for x in linked) or (d.get('deadline_status') == 'response_received' and d.get('control_status') == 'resolved')
        closed = d.get('control_status') in {'resolved', 'superseded'} or bool(linked and all(x['work_category'] == 'completed' for x in linked))
        eligible = a.get('control_deadline_basis') in {'external_rule', 'internal_fallback'}
        waiting = filed and not response and not closed and not a.get('suspended')
        unverified = waiting and (bool(a.get('requires_rule')) if a else not d.get('control_date'))
        missing_date = a.get('source_date_status') == 'missing' if a else not d.get('filing_date')
        source_review = bool(a.get('source_date_review_required'))
        calendar_gap = any('Календарь' in issue and 'не проверен' in issue for issue in a.get('issues', []))
        candidate = bool(a.get('response_candidate') or any(x.get('has_response_candidate') for x in linked))
        d['view'] = dict(filed=filed, responseRecorded=response, closed=closed,
            needsCheck=bool(a.get('requires_rule') or a.get('external_rule_review_required') or d.get('needs_review')),
            overdueEligible=eligible, filingUnverified=d.get('filing_status') != 'confirmed' or not d.get('filing_date'),
            partialResponse=d.get('deadline_status') in {'interim_response_received', 'partially_resolved_awaiting_formal_response'},
            action_ids=[x['action_id'] for x in linked])
        flags = dict(all=True, filed=filed, waiting=waiting,
            elapsed=waiting and eligible and d.get('control_status') == 'control_overdue',
            soon=waiting and eligible and d.get('days_delta') is not None and 0 <= d['days_delta'] <= 7,
            unverified=unverified, missingDates=unverified and missing_date,
            sourceDateReview=unverified and source_review,
            calendarReview=unverified and not missing_date and not source_review and calendar_gap,
            missingRules=unverified and not missing_date and not source_review and not calendar_gap,
            automatic=a.get('origin') == 'automatic', candidates=waiting and candidate,
            responses=filed and response, review=filed and d['view']['needsCheck'])
        for name, flag in flags.items():
            if flag:
                groups[name].append(d['deadline_id'])
    return {'version': 1, 'groups': groups}
ACTION_TYPE_LABELS = {
    "await_response": "Ожидаем ответ",
    "control_deadline": "Контроль срока",
    "cure_deficiencies": "Устранить недостатки",
    "file_appeal": "Подать жалобу",
    "file_motion": "Подать ходатайство",
    "acceptance_expected": "Ожидаем принятие",
}
TRACK_TYPE_LABELS = {
    "administrative_appeal": "Административное обжалование",
    "court_proceeding": "Судебное производство",
    "unclassified": "Контрольный срок",
}
RESPONSE_TYPES = {"responds_to", "response_to", "answers", "substantive_response"}
REACTION_TYPES = {
    "challenges",
    "appeals_or_challenges",
    "appeals",
    "requests_action",
    "follows_up",
}
OUTCOME_LABELS = {
    "account_search_ordered": "розыск счетов и денежных средств",
    "enforcement_opened": "возбуждение исполнительного производства",
    "registered": "регистрация отправки или обращения",
    "denied": "отказ",
    "granted": "удовлетворено",
    "partially_granted": "частично удовлетворено",
    "not_substantive": "информационный ответ без решения по существу",
}
DOCUMENT_KIND_GROUPS = {
    "административный_иск": "Иск / административный иск",
    "иск": "Иск / административный иск",
    "исковое_заявление": "Иск / административный иск",
    "жалоба": "Жалоба",
    "кассационная_жалоба": "Жалоба",
    "частная_жалоба": "Жалоба",
    "заявление": "Заявление / обращение",
    "заявление_об_уточнении_требований": "Заявление / обращение",
    "обращение": "Заявление / обращение",
    "сопроводительное_заявление": "Заявление / обращение",
    "ходатайство": "Ходатайство",
    "проект_ходатайства": "Ходатайство",
    "постановление": "Постановление",
    "постановление_или_сопроводительное": "Постановление",
    "определение": "Судебный акт",
    "решение": "Судебный акт",
    "судебный_акт": "Судебный акт",
    "апелляционное_определение": "Судебный акт",
    "судебное_извещение": "Судебное извещение",
    "извещение": "Судебное извещение",
    "ответ": "Ответ / письмо",
    "сопроводительное_письмо": "Ответ / письмо",
    "уведомление": "Уведомление / квитанция",
    "квитанция": "Уведомление / квитанция",
    "квитанция_или_карточка_подачи": "Уведомление / квитанция",
    "квитанция_или_подтверждение": "Уведомление / квитанция",
    "квитанция_об_отправке": "Уведомление / квитанция",
    "сведения_о_движении_дела": "Карточка дела / сведения",
    "выписка": "Доказательство / приложение",
    "доказательство": "Доказательство / приложение",
    "документ_личности": "Доказательство / приложение",
    "исполнительный_лист": "Доказательство / приложение",
    "справка": "Доказательство / приложение",
    "дополнение": "Дополнение / пояснения",
    "замечания": "Дополнение / пояснения",
    "письменные_объяснения": "Дополнение / пояснения",
    "письменные_пояснения": "Дополнение / пояснения",
    "акт": "Акт / технический документ",
    "протокол_проверки_эп": "Акт / технический документ",
    "технический_акт": "Акт / технический документ",
    "технический_файл": "Акт / технический документ",
    "иной_документ": "Иной документ",
    "проект_или_черновик": "Черновик",
}
NON_ACTIONABLE_INCOMING_SEMANTICS = {
    "delivery_notice",
    "delivery_or_response_notice",
    "fssp_motion_acknowledgment",
    "forwarding_notice",
    "non_substantive_fssp_notice",
    "non_substantive_response",
    "registration_notice",
}
NON_ACTIONABLE_OUTCOMES = {
    "acknowledged_no_decision",
    "attached_to_case",
    "delivered",
    "forwarded",
    "forwarded_for_review",
    "not_substantive",
    "pending_response",
    "registered",
    "registration_evidence_available",
}
MISSING_VALUES = {
    "",
    "not_applicable",
    "not_indicated",
    "unknown",
    "не указана в читаемом тексте",
    "не указан в читаемом тексте",
    "не указано в читаемом тексте",
    "см. author_authority",
}


def clean_text(value: Any) -> str:
    text = html.unescape(str(value or ""))
    text = re.sub(r"<[^>]+>", " ", text)
    text = text.replace("\\", "")
    text = re.sub(r"\s+", " ", text).strip(" /|\t\r\n")
    return text


def is_missing(value: Any) -> bool:
    return clean_text(value).casefold() in MISSING_VALUES


def compact(value: Any, fallback: str = "не указано", limit: int = 110) -> str:
    text = clean_text(value)
    if is_missing(text):
        text = fallback
    return text if len(text) <= limit else text[: limit - 1].rstrip() + "…"


def party_label(*values: Any, fallback: str, limit: int = 110) -> str:
    parts: list[str] = []
    for value in values:
        text = clean_text(value)
        if is_missing(text):
            continue
        if text.casefold() == "частное лицо" and parts:
            continue
        if text not in parts:
            parts.append(text)
    return compact(" / ".join(parts), fallback=fallback, limit=limit)


def document_kind_label(value: Any) -> str:
    raw = clean_text(value)
    normalized = raw.casefold()
    return DOCUMENT_KIND_GROUPS.get(
        normalized, sentence_case(raw.replace("_", " ")) if raw else "Документ"
    )


# Built-in rule: the national bailiff service. Everything that depends on a
# region, a court or the vault owner lives in the authority-alias file
# (see tools/CONFIG.md, GTA_AUTHORITY_ALIASES).
DEFAULT_AUTHORITY_RULES: list[dict[str, Any]] = [
    {
        "canonical": "ФССП России",
        "exact": ["фссп россии"],
        "any": ["федеральная служба судебных приставов"],
    },
]
_AUTHORITY_CONFIG: dict[str, Any] = {}
_AUTHORITY_CONFIG_LOADED = False


def load_authority_aliases(root: Path) -> dict[str, Any]:
    """Read the optional authority-alias file of a vault.

    Format::

        {"owner": {"name": "Full Name", "labels": ["частное лицо"]},
         "rules": [{"canonical": "...", "exact": [...], "all": [...],
                    "any": [...]}]}

    Matching is done on the casefolded text with ``ё`` folded to ``е``.
    """
    path = root / vault_config.layout_path("authority_aliases")
    raw = vault_config.read_json_file(path) or {}
    if not isinstance(raw, dict):
        raise ValueError(f"authority aliases must be a JSON object: {path}")
    return raw


def configure_authority_aliases(root: Path) -> None:
    """Load the alias file of ``root`` for later ``normalize_authority`` calls."""
    global _AUTHORITY_CONFIG, _AUTHORITY_CONFIG_LOADED
    _AUTHORITY_CONFIG = load_authority_aliases(root)
    _AUTHORITY_CONFIG_LOADED = True


def _fold(value: str) -> str:
    return re.sub(r"\s+", " ", value.casefold().replace("ё", "е"))


def _rule_matches(rule: dict[str, Any], lowered: str) -> bool:
    exact = {_fold(item) for item in rule.get("exact", [])}
    if lowered in exact:
        return True
    required = [_fold(item) for item in rule.get("all", [])]
    optional = [_fold(item) for item in rule.get("any", [])]
    if not required and not optional:
        return False
    return all(item in lowered for item in required) and (
        not optional or any(item in lowered for item in optional)
    )


def normalize_authority(value: Any) -> str:
    if not _AUTHORITY_CONFIG_LOADED:
        configure_authority_aliases(vault_config.vault_root())
    text = clean_text(value)
    if is_missing(text):
        return ""
    text = re.sub(r"^(From:|Куда:|•)\s*", "", text).strip()
    lowered = _fold(text).strip(' .;:()«»"')
    owner = _AUTHORITY_CONFIG.get("owner") or {}
    owner_labels = {_fold(item) for item in owner.get("labels", [])}
    if owner.get("name") and lowered in owner_labels:
        return str(owner["name"])
    for rule in [*_AUTHORITY_CONFIG.get("rules", []), *DEFAULT_AUTHORITY_RULES]:
        if _rule_matches(rule, lowered):
            return str(rule["canonical"])
    return text


def surname_candidates(*values: Any) -> list[str]:
    surnames: list[str] = []
    for value in values:
        text = clean_text(value)
        if is_missing(text):
            continue
        text = re.sub(
            r"\b(?:судья|председатель|пристав|начальник|руководитель|заявитель|административный истец|от|кому|куда)\b[:\s]*",
            "",
            text,
            flags=re.IGNORECASE,
        )
        for segment in re.split(r"[/,;|]", text):
            segment = segment.strip()
            full_name = re.match(
                r"^([А-ЯЁ][а-яё-]{2,})\s+[А-ЯЁ][а-яё-]{2,}\s+[А-ЯЁ][а-яё-]{2,}", segment
            )
            initials = re.match(r"^([А-ЯЁ][а-яё-]{2,})\s+[А-ЯЁ]\.\s*[А-ЯЁ]\.?", segment)
            single = re.fullmatch(
                r"([А-ЯЁ][а-яё-]{2,}(?:ова|ева|ина|ская|ский|цкая|цкий|ов|ев|ин|ын|ко|их|ых|чук|юк|дзе|ян))",
                segment,
            )
            match = full_name or initials or single
            if not match:
                continue
            word = match.group(1)
            if re.search(r"(?:ич|вна|чна)$", word.casefold()):
                parts = segment.split()
                if len(parts) > 1:
                    word = parts[1]
            if word not in surnames:
                surnames.append(word)
    return surnames


def sentence_case(value: str) -> str:
    return value[:1].upper() + value[1:] if value else value


def short_title(
    raw_title: Any, summary: Any = "", document_id: str = "", limit: int = 120
) -> str:
    title = clean_text(raw_title)
    if document_id:
        title = re.sub(rf"^{re.escape(document_id)}\s*[-–]\s*", "", title)
    title = re.sub(
        r"^(Постановление|Жалоба|Заявление|Ходатайство|Иск)\s*/\s*",
        r"\1 ",
        title,
        flags=re.IGNORECASE,
    )
    if not title or title == document_id:
        title = clean_text(summary)
    return compact(title, fallback=document_id or "без названия", limit=limit)


def title_looks_like_header(title: str) -> bool:
    lowered = title.casefold()
    return title.count("/") >= 2 and (
        "главное управление" in lowered
        or "переулок" in lowered
        or "адрес:" in lowered
        or "службы судебных приставов" in lowered
    )


def document_short_title(row: dict[str, Any]) -> str:
    doc_id = str(row.get("document_id") or row.get("node_id") or "")
    title = short_title(row.get("title"), row.get("summary"), doc_id)
    outcome = clean_text(row.get("outcome")).casefold()
    kind = sentence_case(
        compact(row.get("document_kind"), fallback="документ", limit=34)
    )
    number = compact(row.get("registration_number"), fallback="", limit=42)
    if title_looks_like_header(title) and outcome in OUTCOME_LABELS:
        base = f"{kind}: {OUTCOME_LABELS[outcome]}"
        return f"{base} / N {number}" if number else base
    return title


def display_date(row: dict[str, Any]) -> str:
    for field in ("accounting_date", "document_date", "filing_date", "control_date"):
        value = clean_text(row.get(field))
        if re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
            return value
    return "дата не указана"


def document_direction(row: dict[str, Any]) -> str:
    role = clean_text(row.get("procedural_role")).casefold()
    if role.startswith("входящ"):
        return "in"
    if role.startswith("исход"):
        return "out"
    return "neutral"


def document_outcome_tone(row: dict[str, Any], direction: str) -> str:
    if direction == "out":
        return "info"
    if direction == "neutral":
        return "neutral"

    kind = clean_text(row.get("document_kind")).casefold()
    semantic = clean_text(row.get("semantic_role")).casefold()
    outcome = clean_text(row.get("outcome")).casefold()
    current = clean_text(row.get("current_status")).casefold()

    if (
        semantic in NON_ACTIONABLE_INCOMING_SEMANTICS
        or outcome in NON_ACTIONABLE_OUTCOMES
    ):
        return "neutral"
    if "enforcement_opened" in current or "enforcement_opened" in outcome:
        return "info"
    if "response" in semantic or "ответ" in kind:
        if "denied" in outcome or "отказ" in outcome:
            return "bad"
        if "granted" in outcome or "удовлетвор" in outcome:
            return "ok"
        return "ok"
    if "enforcement_act" in semantic:
        return "info"
    return "info"


def process_status(row: dict[str, Any]) -> dict[str, str]:
    current = clean_text(row.get("current_status")).casefold()
    outcome = clean_text(row.get("outcome")).casefold()
    semantic = clean_text(row.get("semantic_role")).casefold()
    kind = clean_text(row.get("document_kind")).casefold()
    combined = " ".join([current, outcome, semantic, kind])

    if "challenged" in current or "обжал" in combined:
        return {"label": "Обжалован", "class": "warn", "scope": "обжалование"}
    if "signature_valid" in combined:
        return {"label": "Подпись верна", "class": "ok", "scope": "проверка"}
    if "hearing_scheduled" in combined:
        return {"label": "Заседание назначено", "class": "info", "scope": "суд"}
    if "dismissed" in combined or "returned" in combined:
        return {"label": "Отказано", "class": "bad", "scope": "суд"}
    if (
        "left_without_movement" in combined
        or "needs_cure" in combined
        or "без движения" in combined
    ):
        return {"label": "Без движения", "class": "warn", "scope": "суд"}
    if (
        "attached" in combined
        or "accounted" in combined
        or "acknowledged" in combined
        or "приобщ" in combined
    ):
        return {"label": "Приобщен", "class": "ok", "scope": "учет"}
    if "registered" in combined:
        return {"label": "Зарегистрирован", "class": "info", "scope": "учет"}
    if "refused" in combined or "denied" in combined or "отказ" in combined:
        return {"label": "Отказано", "class": "bad", "scope": "решение"}
    if "partially" in combined or "частично" in combined:
        return {"label": "Частично удовлетворено", "class": "warn", "scope": "решение"}
    if "granted" in combined or "accepted" in combined or "satisfied" in combined:
        return {"label": "Удовлетворено", "class": "ok", "scope": "решение"}
    if "not_substantive" in combined or "forwarded" in combined:
        return {"label": "Формальный ответ", "class": "neutral", "scope": "ответ"}
    if "answered" in combined or "response_received" in combined or "provided" in combined:
        return {"label": "Ответ получен", "class": "ok", "scope": "ответ"}
    if "pending_response" in combined or "sent_no_response" in combined:
        return {"label": "Ждем ответ", "class": "warn", "scope": "контроль"}
    if "draft" in combined:
        return {"label": "Черновик", "class": "neutral", "scope": "подготовка"}
    if "prepared" in combined or "filed_or_ready" in combined:
        return {"label": "Готов к подаче", "class": "info", "scope": "подготовка"}
    if "submitted" in combined or current == "sent":
        return {"label": "Подан", "class": "info", "scope": "подача"}
    if current == "received" or "received" in current:
        return {"label": "Получен", "class": "info", "scope": "получение"}
    if "issued" in combined:
        return {"label": "Вынесен", "class": "info", "scope": "акт"}
    if "evidence_available" in combined:
        return {"label": "Доказательство", "class": "neutral", "scope": "приложение"}
    return {"label": "На контроле", "class": "neutral", "scope": "контроль"}


def deadline_severity(deadlines: list[dict[str, Any]]) -> dict[str, Any]:
    deadlines = [d for d in deadlines if d.get('control_status') not in {'resolved','superseded','suspended'}
        and d.get('deadline_status') not in deadline_rules.TERMINAL]
    review = next((item for item in deadlines if item.get("needs_review")), None)
    if review:
        return {
            "severity": "urgent",
            "reason": "Контрольная точка помечена needs_review",
            "chain_id": (review.get("chain_ids") or [None])[0],
            "control_date": review.get("control_date"),
            "title": review.get("title"),
            "deadline_status": review.get("deadline_status"),
        }
    overdue = next(
        (
            item
            for item in deadlines
            if (item.get("days_delta") is not None and item["days_delta"] < 0)
            or item.get("deadline_status") == "overdue"
        ),
        None,
    )
    if overdue:
        return {
            "severity": "urgent",
            "reason": "Есть активный контрольный срок в прошлом",
            "chain_id": (overdue.get("chain_ids") or [None])[0],
            "control_date": overdue.get("control_date"),
            "title": overdue.get("title"),
            "deadline_status": overdue.get("deadline_status"),
        }
    soon = next(
        (
            item
            for item in deadlines
            if item.get("days_delta") is not None and 0 <= item["days_delta"] <= 14
        ),
        None,
    )
    if soon:
        return {
            "severity": "soon",
            "reason": "Контрольная дата в ближайшие 14 дней",
            "chain_id": (soon.get("chain_ids") or [None])[0],
            "control_date": soon.get("control_date"),
            "title": soon.get("title"),
            "deadline_status": soon.get("deadline_status"),
        }
    return {
        "severity": None,
        "reason": "",
        "chain_id": None,
        "control_date": None,
        "title": None,
        "deadline_status": None,
    }


def counterparty_label(doc: dict[str, Any]) -> str:
    direction = doc.get("direction")
    if direction == "in":
        return doc.get("from_label", "")
    if direction == "out":
        return doc.get("to_label", "")
    to_label = doc.get("to_label", "")
    if to_label and to_label != "адресат не извлечён":
        return to_label
    return doc.get("from_label", "")


def is_authority_filter(value: str) -> bool:
    lowered = value.casefold().replace("ё", "е")
    if re.search(r"\b[а-я-]{3,}\s+[а-я]\.\s*[а-я]\.?", lowered):
        return False
    if re.search(
        r"\b(?:судья|судье|пристав|начальник)\s+[а-я-]{3,}\s+[а-я-]{3,}\s+[а-я-]{3,}",
        lowered,
    ):
        return False
    return any(
        marker in lowered
        for marker in (
            "суд",
            "фссп",
            "осп",
            "прокуратур",
            "коллегия судей",
            "судебного департамента",
        )
    )


def challenges_index(
    relations: list[dict[str, Any]],
) -> dict[str, list[dict[str, Any]]]:
    by_document: dict[str, list[dict[str, Any]]] = {}
    for rel in relations:
        if rel.get("relation_type") != "challenges":
            continue
        by_document.setdefault(rel["source_node_id"], []).append(
            {**rel, "doc_role": "source"}
        )
        by_document.setdefault(rel["target_node_id"], []).append(
            {**rel, "doc_role": "target"}
        )
    return by_document


def appeal_details(
    document_id: str, challenges_by_document: dict[str, list[dict[str, Any]]]
) -> list[dict[str, Any]]:
    details = []
    for rel in challenges_by_document.get(document_id, []):
        if rel["doc_role"] == "source":
            other_id, other_label, direction = (
                rel["target_node_id"],
                rel["target_label"],
                "challenges",
            )
        else:
            other_id, other_label, direction = (
                rel["source_node_id"],
                rel["source_label"],
                "challenged_by",
            )
        details.append(
            {
                "doc_id": other_id,
                "direction": direction,
                "title": other_label,
                "chain_id": rel.get("chain_id"),
            }
        )
    return details


def deadline_index(
    deadlines: dict[str, list[dict[str, Any]]],
) -> dict[str, list[dict[str, Any]]]:
    by_document: dict[str, list[dict[str, Any]]] = {}
    for item in deadlines["all"]:
        for document_id in item.get("document_ids", []):
            by_document.setdefault(document_id, []).append(item)
    return by_document


def enrich_documents(
    docs: list[dict[str, Any]],
    deadlines_by_document: dict[str, list[dict[str, Any]]],
    challenges_by_document: dict[str, list[dict[str, Any]]],
) -> None:
    for doc in docs:
        doc_id = str(doc.get("document_id") or doc.get("node_id") or "")
        related_deadlines = deadlines_by_document.get(doc_id, [])
        direction = document_direction(doc)
        deadline_info = deadline_severity(related_deadlines)
        doc["display_date"] = display_date(doc)
        doc["kind_label"] = document_kind_label(doc.get("document_kind"))
        doc["from_label"] = party_label(
            doc.get("author_person"),
            doc.get("author_authority"),
            fallback="отправитель не извлечён",
        )
        doc["to_label"] = party_label(
            doc.get("target_authority"),
            doc.get("target_addressee"),
            doc.get("target_person"),
            fallback="адресат не извлечён",
        )
        doc["short_title"] = document_short_title(doc)
        doc["direction"] = direction
        doc["outcome_tone"] = document_outcome_tone(doc, direction)
        status = process_status(doc)
        # Dynamic control badge never overwrites the source document status.
        active_controls = [d for d in related_deadlines if d.get('control_status') not in {'resolved','superseded','suspended'}]
        if direction == 'out' and any(d.get('control_status')=='control_overdue' for d in active_controls):
            status={'label':'Просрочен контроль','class':'bad','scope':'внутренний контроль от даты документа'}
        elif direction == 'out' and any(d.get('control_status')=='due_today' for d in active_controls):
            status={'label':'Срок контроля сегодня','class':'warn','scope':'внутренний контроль от даты документа'}
        doc["process_status_label"] = status["label"]
        doc["process_status_class"] = status["class"]
        doc["process_status_scope"] = status["scope"]
        doc["counterparty_label"] = counterparty_label(doc)
        doc["deadline_severity"] = deadline_info["severity"]
        doc["deadline_severity_reason"] = deadline_info["reason"]
        doc["deadline_chain_id"] = deadline_info["chain_id"]
        doc["deadline_control_date"] = deadline_info["control_date"]
        doc["deadline_title"] = deadline_info["title"]
        doc["deadline_status"] = deadline_info["deadline_status"]
        doc["appeal_flag"] = doc_id in challenges_by_document
        doc["appeal_details"] = appeal_details(doc_id, challenges_by_document)
        doc["deadline_ids"] = [item["deadline_id"] for item in related_deadlines]
        doc["authority_filters"] = [
            value
            for value in {
                normalize_authority(doc.get("author_authority")),
                normalize_authority(doc.get("target_authority")),
                normalize_authority(doc.get("target_addressee")),
            }
            if value and is_authority_filter(value)
        ]
        doc["person_filters"] = surname_candidates(
            doc.get("author_person"),
            doc.get("target_addressee"),
            doc.get("target_person"),
        )
        doc["surname_filters"] = doc["person_filters"]


def obsidian_uri(vault_name: str, note_path: str) -> str:
    return f"obsidian://open?vault={quote(vault_name)}&file={quote(note_path, safe='/.-_')}"


PRIMARY_SOURCE_PATH_PATTERN = re.compile(
    r"^- primary_source_path:\s*`([^`]*)`", re.MULTILINE
)


def extract_source_file_path(markdown_text: str) -> str | None:
    match = PRIMARY_SOURCE_PATH_PATTERN.search(markdown_text)
    if not match:
        return None
    candidate = match.group(1).strip()
    if not candidate or candidate.casefold() == "unknown":
        return None
    return candidate


class ClosingConnection(sqlite3.Connection):
    """SQLite connection whose ``with`` block also closes it.

    The standard connection only ends a transaction on ``__exit__`` and leaves
    the handle open, which surfaces as a ResourceWarning.
    """

    def __exit__(self, *exc_info: Any) -> bool | None:
        try:
            return super().__exit__(*exc_info)
        finally:
            self.close()


def connect(db_path: Path) -> sqlite3.Connection:
    if not db_path.exists():
        raise FileNotFoundError(f"Graph database not found: {db_path}")
    con = sqlite3.connect(db_path, factory=ClosingConnection)
    con.row_factory = sqlite3.Row
    return con


def rows(
    con: sqlite3.Connection, sql: str, params: tuple[Any, ...] = ()
) -> list[dict[str, Any]]:
    return [dict(row) for row in con.execute(sql, params)]


def parse_json_list(value: str | None) -> list[str]:
    if not value:
        return []
    try:
        parsed = json.loads(value)
    except json.JSONDecodeError:
        return []
    return [str(item) for item in parsed] if isinstance(parsed, list) else []


def parse_date(value: str | None) -> dt.date | None:
    if not value:
        return None
    try:
        return dt.date.fromisoformat(value[:10])
    except ValueError:
        return None


def parse_today(value: str | dt.date | None) -> dt.date:
    if isinstance(value, dt.date):
        return value
    return iso_today(value)


def iso_today(value: str | None = None) -> dt.date:
    return dt.date.fromisoformat(value) if value else deadline_rules.today_local()


def add_obsidian_links(root: Path, docs: list[dict[str, Any]]) -> None:
    vault_name = vault_config.obsidian_vault_name(root)
    for doc in docs:
        doc["obsidian_uri"] = obsidian_uri(
            vault_name, str(doc.get("snapshot_path") or "")
        )


def fetch_documents(con: sqlite3.Connection, root: Path) -> list[dict[str, Any]]:
    docs = rows(
        con,
        f"""
        SELECT document_id, snapshot_path, title, summary, document_kind,
               procedural_role, semantic_role, outcome, next_action,
               document_date, accounting_date, author_person, author_authority,
               target_authority, target_addressee, target_person,
               submission_number, registration_number, related_enforcement_number,
               current_status, confidence, needs_review
        FROM documents
        ORDER BY ({DATE_SORT_KEY} IS NULL), {DATE_SORT_KEY} DESC, document_id DESC
        """,
    )
    add_obsidian_links(root, docs)
    return docs


def fetch_assessments(con):
    if not con.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='deadline_assessments'").fetchone():
        return {}
    return {row[0]:json.loads(row[1]) for row in con.execute('SELECT deadline_id,assessment_json FROM deadline_assessments')}


def fetch_deadlines(
    con: sqlite3.Connection, today: dt.date
) -> dict[str, list[dict[str, Any]]]:
    all_deadlines = rows(
        con,
        """
        SELECT deadline_id, title, document_ids_json, chain_ids_json,
               deadline_type, deadline_status, filing_status, filing_date,
               filing_channel, control_date, escalation_date, target_authority,
               legal_basis, next_action, calendar_sync_status, calendar_event_id,
               needs_review
        FROM deadlines
        ORDER BY control_date ASC, deadline_id ASC
        """,
    )
    assessments = fetch_assessments(con)
    # A reviewed response/completion in the append-only journal outranks dates.
    action_rows = rows(con, 'SELECT deadline_ids_json,state,supporting_document_id,source_event_id FROM control_actions')
    reopened = {i for a in action_rows if a['source_event_id'] and a['state'] not in {'completed','closed','cancelled','canceled','response_received'} and not a['supporting_document_id'] for i in parse_json_list(a['deadline_ids_json'])}
    resolved = {i for a in action_rows if a['state'] in {'completed','closed','cancelled','canceled'}
        or (a['state']=='needs_decision' and a['supporting_document_id']) for i in parse_json_list(a['deadline_ids_json'])}
    for deadline in all_deadlines:
        deadline["document_ids"] = parse_json_list(
            deadline.pop("document_ids_json", "")
        )
        deadline["chain_ids"] = parse_json_list(deadline.pop("chain_ids_json", ""))
        control = parse_date(deadline.get("control_date"))
        deadline["days_delta"] = (control - today).days if control else None
        if deadline['deadline_id'] in assessments:
            assessment = dict(assessments[deadline['deadline_id']])
            if deadline['deadline_id'] in reopened:
                assessment['terminal']=False
            if deadline['deadline_id'] in resolved:
                assessment['terminal']=True
            assessment=deadline_rules.runtime(assessment,today)
            deadline['calculation']=assessment
            deadline['registry_control_date']=deadline['control_date']
            deadline['registry_filing_date']=deadline['filing_date']
            deadline['control_date']=assessment['due_date'] or ''
            deadline['days_delta']=assessment['days_delta']
            deadline['control_status']=assessment['status']
            if assessment.get('filing_date') and deadline['filing_status']!='not_applicable':
                deadline['filing_date']=assessment['filing_date']

    active = [
        d
        for d in all_deadlines
        if (d.get('control_status') not in {'resolved','superseded','suspended'} if d.get('calculation')
            else str(d.get("deadline_status") or "") in ACTIVE_DEADLINE_STATUSES)
    ]
    overdue = [
        d
        for d in active
        if (d.get("days_delta") is not None and d["days_delta"] < 0)
        or (not d.get('calculation') and d.get("deadline_status") == "overdue")
    ]
    due_soon = [
        d
        for d in active
        if d.get("days_delta") is not None and 0 <= d["days_delta"] <= 14
    ]
    review = [d for d in active if int(d.get("needs_review") or 0) == 1 or d.get('calculation',{}).get('requires_rule')]
    return {
        "all": all_deadlines,
        "overdue": overdue,
        "due_soon": due_soon,
        "review": review,
    }


def display_action_state(row: dict[str, Any], today: dt.date) -> dict[str, Any]:
    due = parse_date(str(row.get("due_date") or ""))
    state = clean_text(row.get("state")) or "needs_review"
    if state == "completed":
        return {
            "display_state": "completed",
            "queue_bucket": "completed",
            "severity": 4,
        }
    if state in {'needs_decision','response_received'}:
        return {'display_state':state, 'queue_bucket':'requires_action', 'severity':1}
    if row.get("candidate_document_id") and not row.get("supporting_document_id"):
        return {
            "display_state": "candidate_response_review",
            "queue_bucket": "review",
            "severity": 2,
        }
    if int(row.get("needs_review") or 0):
        return {
            "display_state": "needs_review",
            "queue_bucket": "review",
            "severity": 2,
        }
    if due and due < today:
        return {
            "display_state": "overdue",
            "queue_bucket": "requires_action",
            "severity": 0,
        }
    if state in {"awaiting_response", "acceptance_expected"}:
        return {
            "display_state": state,
            "queue_bucket": "awaiting_response",
            "severity": 1,
        }
    return {
        "display_state": state,
        "queue_bucket": "requires_action",
        "severity": 1,
    }


def fetch_actions(
    con: sqlite3.Connection, today: str | dt.date | None = None
) -> list[dict[str, Any]]:
    current_day = parse_today(today)
    actions = rows(
        con,
        """
        SELECT action_id, track_type, track_id, stage_id, parent_stage_id,
               action_type, state, title, basis_document_ids_json,
               chain_ids_json, deadline_ids_json, supporting_document_id,
               candidate_document_id, due_date, due_date_source, route_from,
               route_to, court_name, case_number, procedural_instance,
               needs_review, updated_at, source_event_id
        FROM control_actions
        """,
    )
    assessments = fetch_assessments(con)
    for action in actions:
        action["basis_document_ids"] = parse_json_list(
            action.pop("basis_document_ids_json", "")
        )
        action["chain_ids"] = parse_json_list(action.pop("chain_ids_json", ""))
        action["deadline_ids"] = parse_json_list(action.pop("deadline_ids_json", ""))
        calculated = [dict(assessments[i]) for i in action['deadline_ids'] if i in assessments]
        for calculation in calculated:
            if action['source_event_id'] and action['state'] not in {'completed','closed','cancelled','canceled','response_received'} and not action['supporting_document_id']:
                calculation['terminal'] = False
            if action['state'] in {'completed', 'closed', 'cancelled', 'canceled'} or (action['state'] in {'needs_decision', 'response_received'} and action['supporting_document_id']):
                calculation['terminal'] = True
        calculated = [deadline_rules.runtime(a, current_day) for a in calculated]
        calculated.sort(key=lambda a: (
            not (a.get('status') == 'control_overdue' and a.get('control_deadline_basis') in {'external_rule', 'internal_fallback'}),
            a.get('status') in {'resolved', 'superseded', 'suspended'},
            a.get('due_date') or '9999', a.get('rule_id') or ''))
        action['calculations'] = calculated
        if calculated:
            a = calculated[0]
            action['calculation'] = a
            action['registry_due_date'] = action['due_date']
            action['due_date'] = a['due_date'] or ''
            action['due_date_source'] = a['formula'] or a['basis']
        classify_work_action(action, current_day)
        due = parse_date(str(action.get("due_date") or ""))
        action["days_delta"] = (due - current_day).days if due else None
        action["action_type_label"] = ACTION_TYPE_LABELS.get(
            clean_text(action.get("action_type")), clean_text(action.get("action_type")) or "Действие"
        )
        action["track_label"] = TRACK_TYPE_LABELS.get(
            clean_text(action.get("track_type")), clean_text(action.get("track_type")) or "Цепочка"
        )
        action["route_label"] = " -> ".join(
            part
            for part in [
                clean_text(action.get("route_from")) or "Вы",
                clean_text(action.get("route_to"))
                or clean_text(action.get("court_name"))
                or "Адресат не указан",
            ]
            if part
        )
    return sorted(
        actions,
        key=lambda row: (
            int(row["severity"]) if row.get("severity") is not None else 9,
            parse_date(str(row.get("due_date") or "")) or dt.date.max,
            str(row.get("action_id") or ""),
        ),
    )


def bucket_actions(actions: list[dict[str, Any]]) -> dict[str, list[dict[str, Any]]]:
    buckets = {bucket: [] for bucket in ACTION_BUCKETS}
    for action in actions:
        bucket = str(action.get("queue_bucket") or "requires_action")
        buckets.setdefault(bucket, []).append(action)
    return buckets


def action_stats(actions: list[dict[str, Any]]) -> dict[str, int]:
    stats = {bucket: 0 for bucket in ACTION_BUCKETS}
    for action in actions:
        bucket = str(action.get("queue_bucket") or "requires_action")
        stats[bucket] = stats.get(bucket, 0) + 1
    stats["all"] = len(actions)
    stats["overdue"] = sum(1 for action in actions if action.get("display_state") in {"overdue","control_overdue"})
    return stats


def action_reason_stats(actions: list[dict[str, Any]]) -> dict[str, int]:
    reasons = {
        'overdue_control': 0, 'control_due_soon': 0,
        'verify_candidate_response': 0, 'assess_confirmed_response': 0,
        'verify_response_status': 0, 'awaiting_response': 0,
        'verify_control_data': 0, 'completed': 0,
    }
    for action in actions:
        reason = str(action.get('action_reason') or 'verify_control_data')
        reasons[reason] = reasons.get(reason, 0) + 1
    return reasons


def document_lookup(documents: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    return {
        str(doc.get("document_id")): {
            "document_id": doc.get("document_id"),
            "title": doc.get("title"),
            "short_title": doc.get("short_title") or short_title(doc.get("title"), doc.get("summary"), doc.get("document_id")),
            "snapshot_path": doc.get("snapshot_path"),
            "obsidian_uri": doc.get("obsidian_uri"),
        }
        for doc in documents
    }


def fetch_track_detail(con: sqlite3.Connection, action_id: str) -> dict[str, Any] | None:
    action = rows(
        con,
        "SELECT * FROM control_actions WHERE action_id = ?",
        (action_id,),
    )
    if not action:
        return None
    item = action[0]
    basis_ids = parse_json_list(item.get("basis_document_ids_json"))
    chain_ids = parse_json_list(item.get("chain_ids_json"))
    deadline_ids = parse_json_list(item.get("deadline_ids_json"))
    doc_ids = set(basis_ids)
    for key in ("supporting_document_id", "candidate_document_id"):
        if item.get(key):
            doc_ids.add(str(item[key]))
    documents = []
    if doc_ids:
        placeholders = ",".join("?" for _ in doc_ids)
        documents = rows(
            con,
            f"""
            SELECT document_id, snapshot_path, title, summary, document_kind,
                   procedural_role, semantic_role, outcome, document_date,
                   accounting_date, author_authority, target_authority
            FROM documents
            WHERE document_id IN ({placeholders})
            ORDER BY ({DATE_SORT_KEY} IS NULL), {DATE_SORT_KEY} DESC, document_id DESC
            """,
            tuple(sorted(doc_ids)),
        )
    deadlines = []
    if deadline_ids:
        placeholders = ",".join("?" for _ in deadline_ids)
        deadlines = rows(
            con,
            f"SELECT * FROM deadlines WHERE deadline_id IN ({placeholders}) ORDER BY control_date, deadline_id",
            tuple(deadline_ids),
        )
    return {
        "action_id": action_id,
        "basis_document_ids": basis_ids,
        "chain_ids": chain_ids,
        "deadline_ids": deadline_ids,
        "documents": documents,
        "deadlines": deadlines,
    }


def fetch_relations(con: sqlite3.Connection) -> list[dict[str, Any]]:
    return rows(
        con,
        """
        SELECT r.relation_id, r.source_node_id, sn.label AS source_label,
               r.target_node_id, tn.label AS target_label, r.relation_type,
               r.chain_id, r.anchor, r.confidence, r.review_status,
               r.source_note, r.source_path, r.source_line
        FROM relations r
        JOIN graph_nodes sn ON sn.node_id = r.source_node_id
        JOIN graph_nodes tn ON tn.node_id = r.target_node_id
        ORDER BY r.chain_id, r.relation_id
        """,
    )


def fetch_chains(con: sqlite3.Connection) -> list[dict[str, Any]]:
    return rows(
        con,
        """
        SELECT c.chain_id, c.chain_subject, c.chain_type, c.anchor_document_id,
               c.anchor_number, c.current_status, c.next_action,
               COUNT(DISTINCT cm.node_id) AS document_count,
               COUNT(DISTINCT r.relation_id) AS relation_count
        FROM chains c
        LEFT JOIN chain_members cm ON cm.chain_id = c.chain_id
        LEFT JOIN relations r ON r.chain_id = c.chain_id
        GROUP BY c.chain_id
        ORDER BY document_count DESC, relation_count DESC, c.chain_id
        """,
    )


def fetch_chain_members(con: sqlite3.Connection, root: Path) -> list[dict[str, Any]]:
    date_key = date_sort_key("d")
    members = rows(
        con,
        f"""
        SELECT cm.chain_id, cm.node_id AS document_id, d.title, d.document_kind,
               d.procedural_role, d.semantic_role, d.outcome, d.next_action,
               d.document_date, d.accounting_date, d.author_person, d.author_authority,
               d.target_authority, d.target_addressee, d.target_person, d.current_status, d.confidence,
               d.needs_review, d.summary, d.snapshot_path
        FROM chain_members cm
        LEFT JOIN documents d ON d.document_id = cm.node_id
        ORDER BY cm.chain_id, ({date_key} IS NULL), {date_key}, d.document_id
        """,
    )
    add_obsidian_links(root, members)
    return members


def subject_is_generic(subject: str) -> bool:
    normalized = clean_text(subject).casefold()
    return (
        not normalized
        or normalized == "unknown"
        or normalized.startswith("цепочка по номеру")
        or normalized.startswith("ответная цепочка n")
    )


def build_chain_display_name(
    chain: dict[str, Any], members: list[dict[str, Any]]
) -> str:
    subject = compact(chain.get("chain_subject"), fallback="", limit=120)
    important = [
        member
        for member in members
        if clean_text(member.get("document_kind")).casefold()
        in {"жалоба", "иск", "постановление", "заявление", "ходатайство", "ответ"}
    ] or members
    if subject and not subject_is_generic(subject):
        base = subject
    elif important:
        first = important[0]
        kind = compact(first.get("document_kind"), fallback="документ", limit=32)
        title = short_title(
            first.get("title"), first.get("summary"), first.get("document_id"), limit=90
        )
        base = (
            title
            if title.casefold().startswith(kind.casefold())
            else f"{kind}: {title}"
        )
        anchor = compact(chain.get("anchor_number"), fallback="", limit=42)
        if anchor:
            base = f"{base} · N {anchor}"
    else:
        base = compact(chain.get("chain_id"), fallback="цепочка", limit=80)
    count = int(chain.get("document_count") or len(members) or 0)
    return f"{base} ({count} док.)"


def enrich_chains(
    chains: list[dict[str, Any]], chain_members: list[dict[str, Any]]
) -> None:
    members_by_chain: dict[str, list[dict[str, Any]]] = {}
    for member in chain_members:
        members_by_chain.setdefault(str(member.get("chain_id")), []).append(member)
    for chain in chains:
        chain["display_name"] = build_chain_display_name(
            chain, members_by_chain.get(str(chain.get("chain_id")), [])
        )


def build_facets(documents: list[dict[str, Any]]) -> dict[str, list[dict[str, Any]]]:
    def counted(field: str) -> list[dict[str, Any]]:
        counts: dict[str, int] = {}
        for doc in documents:
            values = doc.get(field)
            if not isinstance(values, list):
                values = [values]
            for value in values:
                text = clean_text(value)
                if not text:
                    continue
                counts[text] = counts.get(text, 0) + 1
        return [
            {"value": value, "label": f"{value} ({count})", "count": count}
            for value, count in sorted(
                counts.items(), key=lambda item: (-item[1], item[0].casefold())
            )
        ]

    return {
        "document_kinds": counted("kind_label"),
        "authorities": counted("authority_filters"),
        "people": counted("person_filters"),
        "surnames": counted("surname_filters"),
    }


def fetch_open_loops(
    con: sqlite3.Connection, root: Path
) -> dict[str, list[dict[str, Any]]]:
    response_placeholders = ",".join("?" for _ in RESPONSE_TYPES)
    reaction_placeholders = ",".join("?" for _ in REACTION_TYPES)
    outgoing = rows(
        con,
        f"""
        SELECT d.document_id, d.snapshot_path, d.title, d.document_kind,
               d.procedural_role, d.semantic_role, d.outcome, d.summary,
               d.document_date, d.accounting_date, d.author_person, d.author_authority,
               d.target_authority, d.target_addressee, d.target_person, d.current_status, d.needs_review,
               'В базе не найден связанный ответ на этот исходящий документ' AS reason
        FROM documents d
        WHERE (
            d.procedural_role LIKE '%исходящ%'
            OR (
                d.procedural_role NOT LIKE '%входящ%'
                AND (
                    d.semantic_role IN ('complaint', 'petition', 'application')
                    OR d.document_kind IN ('жалоба', 'ходатайство', 'заявление', 'иск')
                )
            )
        )
        AND NOT EXISTS (
            SELECT 1 FROM relations r
            WHERE r.target_node_id = d.document_id
              AND r.relation_type IN ({response_placeholders})
        )
        ORDER BY ({date_sort_key("d")} IS NULL), {date_sort_key("d")} DESC, d.document_id DESC
        """,
        tuple(sorted(RESPONSE_TYPES)),
    )
    incoming = rows(
        con,
        f"""
        SELECT d.document_id, d.snapshot_path, d.title, d.document_kind,
               d.procedural_role, d.semantic_role, d.outcome, d.summary,
               d.document_date, d.accounting_date, d.author_person, d.author_authority,
               d.target_authority, d.target_addressee, d.target_person, d.current_status, d.needs_review,
               'В базе не найдена связанная жалоба, ходатайство или другое действие по этому входящему документу' AS reason
        FROM documents d
        WHERE d.procedural_role LIKE '%входящ%'
        AND COALESCE(d.semantic_role, '') NOT IN ({",".join("?" for _ in NON_ACTIONABLE_INCOMING_SEMANTICS)})
        AND COALESCE(d.outcome, '') NOT IN ({",".join("?" for _ in NON_ACTIONABLE_OUTCOMES)})
        AND NOT EXISTS (
            SELECT 1 FROM relations r
            WHERE r.target_node_id = d.document_id
              AND r.relation_type IN ({reaction_placeholders})
        )
        ORDER BY ({date_sort_key("d")} IS NULL), {date_sort_key("d")} DESC, d.document_id DESC
        """,
        tuple(sorted(NON_ACTIONABLE_INCOMING_SEMANTICS))
        + tuple(sorted(NON_ACTIONABLE_OUTCOMES))
        + tuple(sorted(REACTION_TYPES)),
    )
    review = rows(
        con,
        f"""
        SELECT document_id, snapshot_path, title, summary, document_kind,
               procedural_role, semantic_role, outcome, document_date,
               accounting_date, author_person, author_authority, target_authority, target_addressee, target_person,
               current_status, needs_review,
               'needs_review = 1' AS reason
        FROM documents
        WHERE needs_review = 1
        ORDER BY ({DATE_SORT_KEY} IS NULL), {DATE_SORT_KEY} DESC, document_id DESC
        """,
    )
    add_obsidian_links(root, outgoing)
    add_obsidian_links(root, incoming)
    add_obsidian_links(root, review)
    return {
        "outgoing_without_direct_response": outgoing,
        "incoming_without_direct_reaction": incoming,
        "documents_needing_review": review,
    }


def build_dashboard_payload(
    root: Path, db_path: Path | None = None, today: str | None = None
) -> dict[str, Any]:
    root = root.resolve()
    db_path = db_path or root / DEFAULT_GRAPH_DB
    configure_authority_aliases(root)
    current_day = iso_today(today)
    with connect(db_path) as con:
        meta = {
            row["key"]: row["value"]
            for row in con.execute("SELECT key, value FROM meta")
        }
        deadlines = fetch_deadlines(con, current_day)
        deadlines_by_document = deadline_index(deadlines)
        relations = fetch_relations(con)
        challenges_by_document = challenges_index(relations)
        documents = fetch_documents(con, root)
        enrich_documents(documents, deadlines_by_document, challenges_by_document)
        actions = fetch_actions(con, current_day)
        facets = build_facets(documents)
        chains = fetch_chains(con)
        chain_members = fetch_chain_members(con, root)
        open_loops = fetch_open_loops(con, root)
        enrich_documents(chain_members, deadlines_by_document, challenges_by_document)
        enrich_documents(
            open_loops["outgoing_without_direct_response"],
            deadlines_by_document,
            challenges_by_document,
        )
        enrich_documents(
            open_loops["incoming_without_direct_reaction"],
            deadlines_by_document,
            challenges_by_document,
        )
        enrich_documents(
            open_loops["documents_needing_review"],
            deadlines_by_document,
            challenges_by_document,
        )
        enrich_chains(chains, chain_members)
        stats = {
            "documents": len(documents),
            "relations": len(relations),
            "chains": len(chains),
            "deadlines": len(deadlines["all"]),
            "overdue_deadlines": len(deadlines["overdue"]),
            "due_soon_deadlines": len(deadlines["due_soon"]),
            "deadline_review": len(deadlines["review"]),
            "documents_needing_review": len(open_loops["documents_needing_review"]),
            "outgoing_without_direct_response": len(
                open_loops["outgoing_without_direct_response"]
            ),
            "incoming_without_direct_reaction": len(
                open_loops["incoming_without_direct_reaction"]
            ),
        }
        stats.update({f"actions_{key}": value for key, value in action_stats(actions).items()})
    deadlines['view'] = deadline_view(deadlines, actions)
    return {
        "today": current_day.isoformat(),
        "vault": root.name,
        "db_path": str(db_path),
        "meta": meta,
        "stats": stats,
        "facets": facets,
        "documents": documents,
        "document_lookup": document_lookup(documents),
        "relations": relations,
        "chains": chains,
        "chain_members": chain_members,
        "deadlines": deadlines,
        "actions": bucket_actions(actions),
        "action_stats": action_stats(actions),
        "action_reason_stats": action_reason_stats(actions),
        "work_queue": work_queue(actions),
        "tracks": {"selected": None},
        "open_loops": open_loops,
    }
