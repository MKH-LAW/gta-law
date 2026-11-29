"""Deterministic, source-preserving deadline classification and calculation.

No external calls, statutory guesses from filenames, or journal writes. The
generated assessment is deliberately separate from the historical registry.
"""
from __future__ import annotations

import datetime as dt
import json
import re

import vault_config

VERSION = '2026-09-22.7'
POLICY_PATH = vault_config.layout_path('deadline_policy')
BASE = 'https://www.consultant.ru/document/'
SOURCES = {
    '229_15': BASE+'cons_doc_LAW_71450/66f64a7d3e76471a82226f3114affda6bbf23b05/',
    '229_126': BASE+'cons_doc_LAW_71450/689b0b5b6d7f4b555af391214c3ca1cf9004f50d/',
    '229_124': BASE+'cons_doc_LAW_71450/aa68a4730f604d649776b2510bba53ba2abb2b22/',
    '229_64_1': BASE+'cons_doc_LAW_71450/29f15e492cd084f1734938b2a0490caef1718ea9/',
    '229_45': BASE+'cons_doc_LAW_71450/',  # law page; article 45 anchor omitted
    '59': BASE+'cons_doc_LAW_59999/23fb391f3632e3f68a11e40c5a7711f3513cc674/',
    'prosecutor': BASE+'cons_doc_LAW_141740/c893714d25980bf372d891edb057e84048190f89/',
    'calendar': 'https://publication.pravo.gov.ru/document/0001202609180037',
    'calendar_2023': 'https://government.ru/docs/46378/',
    'calendar_2024': 'https://publication.pravo.gov.ru/document/0001202308180053',
    'calendar_2025': 'https://government.ru/docs/all/155500/',
    'calendar_2026': 'https://government.ru/docs/all/161028/',
    'calendar_2027': 'https://publication.pravo.gov.ru/document/0001202609180037',
    'gpk_133': BASE+'cons_doc_LAW_39570/904c75bbaa60bc5dcdc604bfec327654b1b7ac14/',
    'gpk_107': BASE+'cons_doc_LAW_39570/24254c74d3cb933b971a7061e1e979ec496c1a44/',
    'kas_127': BASE+'cons_doc_LAW_176147/02a739b482e64cd2ab61e957dfbec1f583efa778/',
    'kas_92': BASE+'cons_doc_LAW_176147/ef3adc41a7deef4af93fc94c8a9d9b4856899cfc/',
    'kas_87': BASE+'cons_doc_LAW_176147/33d6cfcd2d6b1cf818b4cf6fce39d9e8890bac2a/',
    'kas_10': BASE+'cons_doc_LAW_176147/7fa479748a526693c5499ac13e223783b8cb66b2/',
}
RULES = {
    'fssp_complaint': dict(label='Жалоба ФССП в порядке подчинённости', days=10, unit='working', trigger='competent_official_received', basis='ч. 1 ст. 126, ч. 2–3 ст. 15 №229-ФЗ', sources=['229_126','229_15','229_124']),
    'fssp_motion': dict(label='Заявление / ходатайство об исполнительных действиях', days=10, unit='working', trigger='competent_official_received', basis='ч. 5 ст. 64.1, ч. 2–3 ст. 15 №229-ФЗ', sources=['229_64_1','229_15']),
    'fssp_suspend_terminate': dict(label='Пристав: заявление о приостановлении / прекращении ИП', days=3, unit='working', trigger='bailiff_received', basis='ч. 4 ст. 45, ч. 2–3 ст. 15 №229-ФЗ; не окончание ИП и не заявление в суд', sources=['229_45','229_15']),
    'general_59': dict(label='Обращение по №59-ФЗ', days=30, unit='calendar', trigger='authority_registered', basis='ч. 1–2 ст. 12 №59-ФЗ', sources=['59']),
    'prosecutor_general': dict(label='Общее обращение в прокуратуру', days=30, unit='calendar_roll', trigger='authority_registered', basis='п. 5.1, 5.8 Инструкции №45', sources=['prosecutor']),
    'prosecutor_simple': dict(label='Прокуратура: без дополнительной проверки', days=15, unit='calendar_roll', trigger='authority_registered', basis='п. 5.1 Инструкции №45', sources=['prosecutor']),
    'gpk_acceptance': dict(label='Принятие гражданского иска (не рассмотрение по существу)', days=5, unit='working', trigger='court_received', basis='ст. 133, 107 ГПК РФ', sources=['gpk_133','gpk_107']),
    'kas_acceptance': dict(label='Принятие административного иска: общий порядок', days=3, unit='working', trigger='court_received', basis='ст. 127, 92 КАС РФ; проверить специальные категории', sources=['kas_127','kas_92']),
    'kas_preliminary_protection': dict(label='КАС: отдельное заявление о предварительной защите', days=1, unit='working', trigger='court_received_or_defects_cured', basis='ч. 3 ст. 87 КАС РФ; отдельное заявление, не ходатайство внутри иска', sources=['kas_87','kas_92']),
    'kas_acceleration': dict(label='КАС: заявление председателю об ускорении дела', days=1, unit='working', trigger='court_received', basis='ч. 7 ст. 10 КАС РФ: следующий рабочий день; не общий срок рассмотрения дела', sources=['kas_10','kas_92']),
    'court_fixed': dict(label='Дата, установленная судебным актом', days=None, unit='fixed', trigger='court_due_date', basis='Резолютивная часть конкретного судебного акта', sources=[]),
    'court_motion': dict(label='Судебное ходатайство: специальный порядок', days=None, unit='manual', trigger='', basis='Требуется конкретный предмет ходатайства и применимый кодекс', sources=[]),
    'court_proceeding': dict(label='Судебное производство / обжалование', days=None, unit='manual', trigger='', basis='Требуются кодекс, стадия, предмет и событие начала срока; единого срока нет', sources=[]),
    'review': dict(label='Правовой режим требует проверки', days=None, unit='manual', trigger='', basis='Недостаточно данных для нормативного расчёта', sources=[]),
}
INTERNAL_FALLBACK_ID = 'internal_control'
TYPE_RULES = {'фссп_жалоба':'fssp_complaint','фссп_ходатайство':'fssp_motion','обращение_59фз':'general_59',
    'судебное_ходатайство':'court_motion','процессуальный_срок_дела':'court_proceeding',
    'частная_жалоба':'court_proceeding','процессуальный_срок_обжалования':'court_proceeding',
    'судебный_срок_устранения_недостатков':'court_fixed','судебное_заседание':'court_fixed','судебное_извещение':'court_fixed'}
SEMANTIC_RULES = {'fssp_subordination_complaint':'fssp_complaint','enforcement_motion':'fssp_motion',
    'fssp_motion':'fssp_motion','general_appeal_59fz':'general_59','prosecutor_complaint':'prosecutor_general',
    'petition_for_debt_recalculation':'fssp_motion','enforcement_debt_recalculation_motion':'fssp_motion',
    'enforcement_termination_motion':'fssp_suspend_terminate','enforcement_suspension_motion':'fssp_suspend_terminate',
    'court_motion':'court_motion','appeal':'court_proceeding','cassation_complaint':'court_proceeding'}
# Federal five-day calendar. Regional holidays and individual working schedules
# require a separate explicit profile; do not silently treat them as federal.
CALENDAR_TRANSFERS = {
    2023: (['02-24','05-08','11-06'], []),
    2024: (['04-29','04-30','05-10','12-30','12-31'], ['04-27','11-02','12-28']),
    2025: (['05-02','05-08','06-13','11-03','12-31'], ['11-01']),
    2026: (['01-09','03-09','05-11','12-31'], []),
    # Decree No. 1187 of 17.09.2026: Sat 02.01 -> Fri 05.11, Sun 03.01 -> Fri
    # 31.12, Sat 20.02 -> Mon 22.02. Holidays that fall on a weekend move to the
    # next working day (art. 112 Labour Code): 03.05, 10.05, 14.06.
    2027: (['02-22','05-03','05-10','06-14','11-05','12-31'], ['02-20']),
}
HOLIDAYS = {year: {dt.date(year,1,d) for d in range(1,9)} |
    {dt.date.fromisoformat(f'{year}-{s}') for s in ['02-23','03-08','05-01','05-09','06-12','11-04',*extra]}
    for year,(extra,_) in CALENDAR_TRANSFERS.items()}
WORKING_WEEKENDS = {year: {dt.date.fromisoformat(f'{year}-{s}') for s in extra}
    for year,(_,extra) in CALENDAR_TRANSFERS.items()}
# Filing clocks. `confirmed_filing_only` is the neutral default for a new vault:
# nothing is assumed about filing, so no internal clock starts until a filing
# is confirmed (or the human gives filing_date_override). `document_date_as_filing`
# is an opt-in house policy: the document date stands in for the filing date.
CLOCK_PRESUMED = 'document_date_as_filing'
CLOCK_CONFIRMED = 'confirmed_filing_only'
CLOCKS = {CLOCK_PRESUMED, CLOCK_CONFIRMED}
REJECTED_RELATION_STATUSES = {'rejected', 'dismissed', 'rejected_false_positive'}
TERMINAL = {'completed','closed','cancelled','canceled','response_received'}
SOURCE_RESPONSES = {'answered','response_received','response_received_denial','answered_challenged'}


def date(value):
    try:
        return dt.date.fromisoformat(str(value))
    except (ValueError, TypeError):
        return None


def truth(value):
    return value is True or str(value).lower() in {'true','1','yes'}


def today_local():
    """Today in the configured time zone (GTA_TIMEZONE, default Moscow)."""
    return dt.datetime.now(vault_config.timezone()).date()


class CalendarYearError(ValueError):
    """A date falls in a year that has no verified production calendar."""


def working(day):
    # Never fall back to "every weekday is working": a year without a verified
    # calendar must fail loudly (callers turn this into a visible issue).
    if day.year not in HOLIDAYS:
        raise CalendarYearError('Календарь этого года ещё не проверен')
    return day in WORKING_WEEKENDS[day.year] or (day.weekday() < 5 and day not in HOLIDAYS[day.year])


def add_days(start, count, unit):
    if not isinstance(count, int) or isinstance(count, bool) or not 0 <= count <= 366:
        raise ValueError('Недопустимая продолжительность')
    if unit not in {'calendar', 'calendar_roll', 'working'}:
        raise ValueError('Неизвестная единица срока')
    # A plain calendar-day internal control never depends on the production
    # calendar. Working-day calculations and calendar-roll rules do.
    if unit in {'working', 'calendar_roll'} and start.year not in HOLIDAYS:
        raise CalendarYearError('Календарь исходного года ещё не проверен')
    result = start
    if unit == 'working':
        for _ in range(count):
            result += dt.timedelta(days=1)
            while not working(result):
                result += dt.timedelta(days=1)
    else:
        result += dt.timedelta(days=count)
        if unit in {'working', 'calendar_roll'} and result.year not in HOLIDAYS:
            raise CalendarYearError('Календарь года окончания срока ещё не проверен')
        if unit == 'calendar_roll':
            while not working(result):
                result += dt.timedelta(days=1)
    return result


def classify(document, deadline=None):
    """Structured identity outranks heuristics. Unknown/special cases fail closed."""
    deadline = deadline or {}
    explicit = document.get('deadline_rule') or deadline.get('deadline_rule')
    if explicit:
        return (explicit if explicit in RULES else 'review', 'explicit')
    if document.get('deadline_stage') == 'acceptance' and document.get('court_procedure') in {'gpk','kas'}:
        return document['court_procedure']+'_acceptance', 'structured'
    if document.get('court_procedure') == 'kas' and document.get('deadline_stage') == 'preliminary_protection_separate':
        return 'kas_preliminary_protection', 'structured'
    if document.get('court_procedure') == 'kas' and document.get('deadline_stage') == 'acceleration':
        return 'kas_acceleration', 'structured'
    kind = str(document.get('document_kind') or '').lower()
    semantic = str(document.get('semantic_role') or '').lower()
    target = str(document.get('target_authority') or deadline.get('target_authority') or '').lower()
    title = str(document.get('title') or deadline.get('title') or '').lower()
    # Criminal/prosecutorial special procedures and judicial discipline must
    # never silently inherit the generic 30-day public-appeal rule.
    if any(x in kind+' '+semantic+' '+title for x in ['упк','уголовн','сообщение о преступлен','дисциплинарн']) or any(x in target for x in ['ккс','квалификационн']):
        return 'review', 'special_procedure'
    rule = TYPE_RULES.get(deadline.get('deadline_type')) or SEMANTIC_RULES.get(semantic)
    if rule == 'general_59' and 'прокурат' in target:
        rule = 'prosecutor_general'
    if rule:
        return rule, 'structured'
    # Weak guesses are suggestions only: never verified legal classifications.
    # "судебных приставов" is not a court. Match the noun and its cases,
    # not the shared stem, or every unclassified FSSP motion looks judicial.
    court_target = bool(re.search(r'\bсуд(?:а|у|ом|е|ы|ов|ам|ами|ах)?\b', target))
    if court_target and any(x in kind for x in ['иск','апелляц','кассац','частная_жалоба']):
        return 'court_proceeding', 'suggested'
    if court_target and 'ходатай' in kind:
        return 'court_motion', 'suggested'
    if ('фссп' in target or 'пристав' in target or 'осп' in target) and 'жалоб' in kind:
        return 'fssp_complaint', 'suggested'
    if 'прокурат' in target and any(x in kind for x in ['жалоб','обращен','заявлен']):
        return 'prosecutor_general', 'suggested'
    return 'review', 'unknown'


def internal_fallback(policy):
    """Return the expressly authorised internal fallback, or None.

    This is deliberately policy data rather than a guessed legal rule. It is
    used whenever an external rule or its legal trigger is not confirmed.
    """
    fallback = policy.get('fallback_internal_control')
    if not isinstance(fallback, dict):
        return None
    days = fallback.get('days')
    unit = fallback.get('unit')
    if not isinstance(days, int) or isinstance(days, bool) or not 1 <= days <= 366:
        return None
    if unit not in {'calendar', 'working'}:
        return None
    return fallback


def assess(deadline, document, known_ids, policy):
    rule_id, classification = classify(document, deadline)
    rule = RULES[rule_id]
    facts = {**document, **{k:v for k,v in deadline.items() if (str(k).startswith('deadline_') or k in {'court_due_date','court_due_evidence','filing_date_override'}) and k not in {'deadline_type','deadline_status','deadline_id'}}}
    issues = []
    if facts.get('deadline_review_note'):
        issues.append(str(facts['deadline_review_note']))
    if classification == 'suggested':
        issues.append('Классификация предварительная: сверить предмет документа')
    reviewed = truth(facts.get('deadline_rule_reviewed'))
    if not reviewed:
        issues.append('Применимость нормы к этому документу не подтверждена')
    # Control clock (policy 'document_date_as_filing'): document date == filing
    # date. Registration and forwarding MUST NOT postpone this internal control.
    # A separately documented exception can be supplied as filing_date_override.
    presume_filing = policy.get('clock') == CLOCK_PRESUMED
    if presume_filing:
        start = date(facts.get('filing_date_override')) or date(document.get('document_date')) or date(deadline.get('filing_date'))
        start_basis = 'explicit_override' if date(facts.get('filing_date_override')) else 'document_date' if date(document.get('document_date')) else 'registry_filing_date'
    else:
        # Neutral clock: only a human override or a confirmed filing starts it.
        confirmed_date = date(deadline.get('filing_date')) if deadline.get('filing_status') == 'confirmed' else None
        start = date(facts.get('filing_date_override')) or confirmed_date
        start_basis = 'explicit_override' if date(facts.get('filing_date_override')) else 'confirmed_filing_date'
        if not start:
            issues.append('Подача не подтверждена: внутренний срок не запущен (политика confirmed_filing_only)')
    source_date_review_from_year = policy.get('source_date_review_from_year', 2023)
    source_date_review_required = bool(
        start and start.year < source_date_review_from_year and not truth(facts.get('deadline_date_verified'))
    )
    calculation_start = None if source_date_review_required else start
    if source_date_review_required:
        issues.append('Исходная дата до проверяемого периода: подтвердить её по собственному документу, а не по упомянутому акту')
    historical_before_year = policy.get('historical_review_before_year', 2026)
    if start and start.year < historical_before_year:
        issues.append('Историческая применимость нормы требует отдельной сверки; рассчитан внутренний контроль')
    trigger_confirmed = False
    if truth(document.get('needs_review')) or truth(deadline.get('needs_review')):
        issues.append('Исходная запись помечена для сверки')
    if not truth(facts.get('deadline_exceptions_checked')):
        issues.append('Не проверены специальные сроки и приостановления; регистрация контроль не сдвигает')
    if rule_id == 'kas_preliminary_protection':
        issues.append('Проверить оставление заявления без движения и устранение недостатков; внутренний контроль сохраняется от подачи')
    candidate = None
    formula = ''
    fallback = internal_fallback(policy)
    fallback_used = False
    control_rule_id = rule_id
    control_rule_label = rule['label']
    control_basis = rule['basis']
    legal_trigger = date(facts.get('deadline_legal_trigger_date'))
    legal_trigger_evidence = facts.get('deadline_legal_trigger_evidence')
    fixed_confirmed = bool(date(facts.get('court_due_date')) and facts.get('court_due_evidence') in known_ids)
    external_rule_confirmed = bool(
        (rule['unit'] == 'fixed' and fixed_confirmed) or
        (rule['unit'] not in {'manual', 'fixed'} and reviewed and truth(facts.get('deadline_exceptions_checked'))
         and legal_trigger and legal_trigger_evidence in known_ids)
    )
    external_rule_status = ('not_determined' if rule['unit'] == 'manual' else
                            'confirmed' if external_rule_confirmed else 'needs_verification')
    applied_start = legal_trigger if external_rule_confirmed else calculation_start
    applied_unit = rule['unit']
    if rule['unit'] == 'fixed' and not fixed_confirmed:
        issues.append('Нужны дата и документ судебного акта, установившего срок')
    try:
        if rule['unit'] == 'fixed' and fixed_confirmed:
            candidate = date(facts.get('court_due_date'))
            trigger_confirmed = bool(candidate and facts.get('court_due_evidence') in known_ids)
            if not trigger_confirmed:
                candidate = None
                issues.append('Нужны дата и документ судебного акта, установившего срок')
            formula = 'Дата из указанного судебного акта; не относительный срок' if candidate else ''
        elif external_rule_confirmed and legal_trigger:
            candidate = add_days(legal_trigger, rule['days'], rule['unit'])
            formula = f"{legal_trigger.isoformat()} + {rule['days']} " + ('рабочих дней' if rule['unit']=='working' else 'календарных дней')
        elif fallback and calculation_start:
            applied_unit = fallback['unit']
            candidate = add_days(calculation_start, fallback['days'], fallback['unit'])
            fallback_used = True
            control_rule_id = INTERNAL_FALLBACK_ID
            control_rule_label = f"Внутренний контроль: {fallback['days']} " + ('рабочих дней' if fallback['unit'] == 'working' else 'календарных дней')
            control_basis = fallback.get('basis') or 'Политика контроля: применять при отсутствии подтверждённого внешнего срока'
            formula = f"{calculation_start.isoformat()} + {fallback['days']} " + ('рабочих дней' if fallback['unit'] == 'working' else 'календарных дней')
            issues.append(rule['basis'])
            issues.append('Внешний срок не подтверждён: применён внутренний контроль по политике')
        elif calculation_start and rule['unit'] not in {'manual', 'fixed'}:
            # Compatibility for an old policy with no authorised fallback.
            # A policy file should declare the fallback explicitly.
            candidate = add_days(calculation_start, rule['days'], rule['unit'])
            formula = f"{calculation_start.isoformat()} + {rule['days']} " + ('рабочих дней' if rule['unit']=='working' else 'календарных дней')
            if rule['unit']=='calendar_roll':
                formula += '; последний день переносится на рабочий'
            if rule_id == 'general_59' and not working(candidate):
                issues.append('Окончание в нерабочий день: проверить применимый порядок переноса')
        elif rule['unit'] == 'manual':
            issues.append(rule['basis'])
        else:
            issues.append('Нет исходной даты для расчёта')
        # The same extension validation applies to confirmed legal clocks and
        # legacy estimates. An external extension cannot alter internal policy.
        extension = facts.get('deadline_extension_days')
        if isinstance(extension, str) and extension.isdigit():
            extension = int(extension)
        if candidate and not fallback_used and (isinstance(extension, bool) or extension not in (None, '', 0)):
            if rule_id not in {'general_59', 'prosecutor_general', 'prosecutor_simple'}:
                issues.append('Автоматическое продление для этого правила запрещено')
                candidate = None
            elif isinstance(extension, bool) or not isinstance(extension, int) or not 1 <= extension <= 30 or facts.get('deadline_extension_evidence') not in known_ids:
                issues.append('Продление не подтверждено документом или превышает 30 дней')
                candidate = None
            else:
                candidate = add_days(applied_start, rule['days'] + extension, rule['unit'])
                formula += f'; подтверждённое продление +{extension} дней'
    except ValueError as error:
        issues.append(str(error))
        candidate = None
    suspension_requested = truth(facts.get('deadline_suspended'))
    suspended = suspension_requested and facts.get('deadline_suspension_evidence') in known_ids
    if suspension_requested and not suspended:
        issues.append('Приостановление не подтверждено документом: контроль продолжается')
    if suspended:
        candidate = None
        issues.append('Приостановлено: требуется документированное возобновление и перерасчёт')
    # Unverified data never upgrades an estimate to a statutory due date.
    verified = bool(external_rule_confirmed and candidate)
    old = deadline.get('control_date') or ''
    effective = candidate.isoformat() if candidate else ''
    due_kind = 'statutory' if verified else 'user_control' if candidate else 'undetermined'
    return dict(rule_id=control_rule_id, rule_label=control_rule_label, classification=classification,
        rule_version=VERSION, rule_checked_on=policy.get('verified_on'), rule_review_by=policy.get('review_by'),
        basis=control_basis, sources=([] if fallback_used else [SOURCES[x] for x in rule['sources']])+([SOURCES[f'calendar_{year}'] for year in range(applied_start.year,candidate.year+1)] if applied_start and candidate and applied_unit in {'working','calendar_roll'} else []),
        external_reference_sources=[SOURCES[x] for x in rule['sources']],
        calendar_years=sorted(HOLIDAYS),
        legal_trigger_kind=rule['trigger'], legal_trigger_date=legal_trigger.isoformat() if legal_trigger else None,
        legal_trigger_evidence=legal_trigger_evidence if legal_trigger_evidence in known_ids else None,
        trigger_kind=rule['trigger'] if external_rule_confirmed else (CLOCK_PRESUMED if presume_filing else 'confirmed_filing'),
        trigger_date=applied_start.isoformat() if applied_start else None,
        filing_date=start.isoformat() if start else None,
        trigger_basis='documented_legal_trigger' if external_rule_confirmed else start_basis,
        source_date_review_required=source_date_review_required,
        source_date_status=('missing' if not start else 'needs_source_review' if source_date_review_required else
                            'document_date_verified' if truth(facts.get('deadline_date_verified')) else
                            'document_date_presumed' if presume_filing else 'filing_date_confirmed'),
        clock_note=('Подтверждённый внешний срок: дата из судебного акта.' if rule['unit'] == 'fixed' else 'Подтверждённый внешний срок от документированного юридического события.') if external_rule_confirmed else ('Дата документа = дата подачи. Контроль от подачи, без ожидания регистрации. Не вывод о нарушении закона.' if presume_filing else 'Контроль от подтверждённой даты подачи (или явного указания человека), без ожидания регистрации. Не вывод о нарушении закона.'),
        due_date=effective, statutory_due_date=candidate.isoformat() if verified else None,
        estimate_date=candidate.isoformat() if candidate else None,
        registry_control_date=old, date_changed=bool(candidate and old and old!=candidate.isoformat()),
        due_kind=due_kind, formula=formula, issues=list(dict.fromkeys(issues)), suspended=suspended,
        external_rule_id=rule_id if fallback_used else None,
        external_rule_label=rule['label'] if fallback_used else None,
        external_rule_status=external_rule_status,
        external_rule_review_required=external_rule_status != 'confirmed',
        fallback_used=fallback_used,
        control_deadline_basis=(
            'internal_fallback' if fallback_used else
            'external_rule' if candidate and external_rule_confirmed else None
        ),
        requires_rule=not effective,
        terminal=deadline.get('deadline_status') in TERMINAL,
        response_candidate=False, origin='registry')


def outgoing(document):
    role = str(document.get('procedural_role') or '').lower()
    kind = str(document.get('document_kind') or '').lower()
    if any(x in kind for x in ['техническ','квитанц','уведомлен','доказательств','повестк','постановлен','решение','определение']):
        return False
    return ('исходящ' in role or role in {'outgoing','outgoing_document'}) and any(x in kind for x in ['жалоб','ходатай','заявлен','обращен','иск','запрос'])


def compile_controls(deadlines, documents, relations, policy, events=()):
    """Return generated controls and audit records without modifying inputs."""
    if not policy.get('enabled'):
        return list(deadlines), {}
    if policy.get('clock') not in CLOCKS:
        raise ValueError('Неизвестная политика начала контрольного срока')
    docs = {d['document_id']:d for d in documents}
    ids = set(docs)
    linked = {i for d in deadlines for i in d.get('document_ids', [])}
    controls = [dict(d) for d in deadlines]
    response_candidates = {}
    for relation in relations:
        # The relationship index stores the review bucket under `status`; the
        # SQL view calls it `review_status`. Rejected relations never count.
        relation_status = relation.get('review_status') or relation.get('status')
        if relation.get('relation_type') in {'responds_to','response_to','answers','substantive_response'} and relation.get('source') in ids and relation_status not in REJECTED_RELATION_STATUSES:
            response_candidates.setdefault(relation.get('target'),set()).add(relation['source'])
    # Stable auto identities that have journal history must remain resolvable
    # if a later curated control supersedes the generated one.
    event_actions = {e.get('action_id') for e in events}
    for doc_id, d in docs.items():
        auto_id = 'DL-AUTO-'+doc_id
        retained = 'ACT-DEADLINE-'+auto_id in event_actions
        if not outgoing(d) and not retained:
            continue
        if doc_id in linked and not retained:
            continue
        status = str(d.get('current_status') or d.get('outcome') or '').lower()
        if status in {'not_filed','withdrawn','cancelled','template'} and not retained:
            continue
        # Standing filing presumption is labelled, never independent proof.
        presume_filing = policy.get('clock') == CLOCK_PRESUMED
        if presume_filing:
            filing = date(d.get('filing_date_override')) or date(d.get('document_date'))
            filing_status = d.get('filing_status') if d.get('filing_status') in {'confirmed','presumed'} else 'presumed'
        else:
            confirmed = d.get('filing_status') == 'confirmed'
            filing = date(d.get('filing_date_override')) or (date(d.get('filing_date')) if confirmed else None)
            filing_status = 'confirmed' if confirmed and filing else 'unknown'
        controls.append(dict(deadline_id=auto_id,title=d.get('title') or doc_id,
            document_ids=[doc_id],chain_ids=d.get('chain_ids') if isinstance(d.get('chain_ids'),list) else [],
            deadline_type='автоматический_контроль',deadline_status='response_received' if status in SOURCE_RESPONSES else 'needs_review',
            filing_status=filing_status,
            filing_date=filing.isoformat() if filing else '',filing_channel=d.get('filing_channel',''),control_date='',
            target_authority=d.get('target_authority',''),legal_basis='',needs_review=truth(d.get('needs_review')),
            calendar_sync_status='not_needed',source_path=d.get('snapshot_path',''),
            next_action=('Проверить исходную дату, правовой режим и наличие ответа' if presume_filing else
                         'Выяснить, подан ли документ; записать квитанцию или дату подачи; затем проверить правовой режим'),_superseded=doc_id in linked))
    # Replay pair decisions in append-only journal order, preserving history.
    contexts = {}
    control_docs = {c['deadline_id']: c.get('document_ids', []) for c in controls}
    for event in events:
        action_id = event.get('action_id', '')
        context = contexts.setdefault(action_id, {})
        for key in ('basis_document_ids', 'deadline_ids', 'candidate_document_id'):
            if event.get(key):
                context[key] = event[key]
        candidate_id = event.get('candidate_document_id') or context.get('candidate_document_id')
        if candidate_id not in ids or event.get('event_type') not in {'candidate_linked', 'candidate_rejected'}:
            continue
        deadline_ids = context.get('deadline_ids', []) or ([action_id.removeprefix('ACT-DEADLINE-')] if action_id.startswith('ACT-DEADLINE-') else [])
        targets = set(context.get('basis_document_ids', [])) | {i for d in deadline_ids for i in control_docs.get(d, [])}
        for target in targets:
            if event['event_type'] == 'candidate_rejected':
                response_candidates.setdefault(target, set()).discard(candidate_id)
            else:
                response_candidates.setdefault(target, set()).add(candidate_id)
    assessments = {}
    for control in controls:
        matching = [docs[i] for i in control.get('document_ids',[]) if i in docs]
        out = [d for d in matching if outgoing(d)]
        # An incoming answer's date must never replace the outgoing filing date.
        document = out[0] if len(out)==1 else {}
        a = assess(control, document, ids, policy)
        if len(out)>1:
            a['issues'].append('Несколько исходящих документов: проверить общий предмет и начальную дату')
            a['statutory_due_date']=None
            a.update(due_date='', estimate_date=None, due_kind='undetermined', control_deadline_basis=None, requires_rule=True, identity_ambiguous=True)
        if any(response_candidates.get(i) for i in control.get('document_ids',[])):
            a['response_candidate']=True
            a['response_candidate_ids']=sorted({source for i in control.get('document_ids',[]) for source in response_candidates.get(i,())})
            a['issues'].append('В реестре есть связь с ответом: сверить результат, автоматически не закрывать')
        if control['deadline_id'].startswith('DL-AUTO-'):
            a['origin']='automatic'
            a['superseded']=control.get('_superseded',False)
            control['control_date']=a['due_date'] or ''
            control['legal_basis']=a['basis']
            control['needs_review']=bool(a['issues'])
            if not a['terminal']:
                control['deadline_status']='awaiting_response' if a['due_date'] else 'needs_review'
        assessments[control['deadline_id']]=a
    return controls, assessments


def runtime(assessment, today=None):
    today = today or today_local()
    a = dict(assessment)
    day = date(a.get('due_date'))
    a['days_delta']=(day-today).days if day else None
    expired = date(a.get('rule_review_by'))
    if expired and today>expired:
        a['issues']=[*a['issues'],'Пора повторно проверить редакцию нормативного правила']
        if a['due_kind']=='statutory':
            a.update(due_kind='estimate', statutory_due_date=None,
                     external_rule_status='needs_verification', external_rule_review_required=True,
                     control_deadline_basis=None, requires_rule=True)
    if a.get('superseded'):
        state='superseded'
    elif a.get('terminal'):
        state='resolved'
    elif a.get('suspended'):
        state='suspended'
    elif day and day<today:
        state='control_overdue'
    elif day==today:
        state='due_today'
    elif day and 0<(day-today).days<=7:
        state='due_soon'
    elif day:
        state='waiting'
    elif a.get('response_candidate'):
        state='response_review'
    else:
        state='needs_review'
    a['status']=state
    a['alert']=state in {'overdue','control_overdue','due_today','due_soon','needs_review','response_review'}
    return a


def read_policy(root):
    path = root/POLICY_PATH
    return json.loads(path.read_text()) if path.exists() else {}
