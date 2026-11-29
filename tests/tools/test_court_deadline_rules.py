"""Regression checks for the policy-driven internal filing-date clock."""
import copy
import datetime as dt
import unittest

import court_deadline_rules as rules

POLICY = {'enabled': True, 'clock': 'document_date_as_filing', 'verified_on': '2026-09-22', 'review_by': '2026-12-31'}


def document(**extra):
    return dict(document_id='DOC-A', document_date='2026-09-01', procedural_role='исходящий',
                document_kind='жалоба', semantic_role='fssp_subordination_complaint', **extra)


class DeadlineRulesTests(unittest.TestCase):
    def assessment(self, d=None, **extra):
        return rules.assess({'deadline_id': 'D', **extra}, d or document(), {'DOC-A', 'PROOF'}, POLICY)

    def test_user_clock_ignores_registration_and_legacy_filing(self):
        a = self.assessment(document(authority_registered='2026-09-15'), filing_date='2026-09-10', control_date='2026-09-30')
        self.assertEqual(a['trigger_date'], '2026-09-01')
        self.assertEqual(a['due_date'], '2026-09-15')
        self.assertEqual(a['registry_control_date'], '2026-09-30')
        self.assertTrue(a['date_changed'])
        self.assertIsNone(a['statutory_due_date'])
        self.assertEqual(a['due_kind'], 'user_control')

    def test_calendar(self):
        self.assertEqual(sum(rules.working(dt.date(2026,1,1)+dt.timedelta(days=i)) for i in range(365)),247)
        self.assertEqual(rules.add_days(dt.date(2026,2,20),1,'working'),dt.date(2026,2,24))
        self.assertEqual(rules.add_days(dt.date(2026,4,30),10,'working'),dt.date(2026,5,18))
        self.assertEqual(rules.add_days(dt.date(2026,9,4),30,'calendar'),dt.date(2026,10,4))
        self.assertEqual(rules.add_days(dt.date(2026,9,4),30,'calendar_roll'),dt.date(2026,10,5))

    def test_historical_calendars_and_working_saturdays(self):
        for year,total in [(2023,247),(2024,248),(2025,247),(2026,247),(2027,247)]:
            start=dt.date(year,1,1)
            end=dt.date(year+1,1,1)
            self.assertEqual(sum(rules.working(start+dt.timedelta(days=i)) for i in range((end-start).days)),total)
        for day in ['2024-04-27','2024-11-02','2024-12-28','2025-11-01']:
            self.assertTrue(rules.working(dt.date.fromisoformat(day)))
        for day in ['2023-02-24','2023-05-08','2023-11-06','2024-04-29','2024-04-30','2024-05-10','2024-12-30','2024-12-31','2025-05-02','2025-05-08','2025-06-13','2025-11-03','2025-12-31']:
            self.assertFalse(rules.working(dt.date.fromisoformat(day)))
        self.assertEqual(rules.add_days(dt.date(2024,4,26),1,'working'),dt.date(2024,4,27))
        self.assertEqual(rules.add_days(dt.date(2024,12,27),2,'working'),dt.date(2025,1,9))
        self.assertEqual(rules.add_days(dt.date(2025,10,31),1,'working'),dt.date(2025,11,1))
        self.assertEqual(rules.add_days(dt.date(2025,12,30),1,'working'),dt.date(2026,1,12))

    def test_2027_calendar_decree_1187(self):
        # Decree No. 1187 of 17.09.2026: Sat 02.01 -> Fri 05.11,
        # Sun 03.01 -> Fri 31.12, Sat 20.02 -> Mon 22.02.
        self.assertTrue(rules.working(dt.date(2027,2,20)))  # working Saturday
        for day in ['2027-01-01','2027-01-04','2027-01-08','2027-02-22','2027-02-23','2027-03-08',
                    '2027-05-03','2027-05-10','2027-06-14','2027-11-04','2027-11-05','2027-12-31']:
            self.assertFalse(rules.working(dt.date.fromisoformat(day)), day)
        self.assertTrue(rules.working(dt.date(2027,1,11)))
        self.assertFalse(rules.working(dt.date(2027,2,27)))  # ordinary Saturday
        self.assertEqual(rules.add_days(dt.date(2027,2,19),1,'working'),dt.date(2027,2,20))
        self.assertEqual(rules.add_days(dt.date(2026,12,30),1,'working'),dt.date(2027,1,11))

    def test_year_without_calendar_never_means_all_working_days(self):
        for year in (2022, 2028):
            with self.assertRaises(rules.CalendarYearError):
                rules.working(dt.date(year,6,15))
            with self.assertRaises(rules.CalendarYearError):
                rules.add_days(dt.date(year,6,15),1,'working')
            with self.assertRaises(rules.CalendarYearError):
                rules.add_days(dt.date(year,6,15),1,'calendar_roll')
        # A working-day period that ends in an uncalendared year also raises.
        with self.assertRaises(rules.CalendarYearError):
            rules.add_days(dt.date(2027,12,30),5,'working')
        with self.assertRaises(rules.CalendarYearError):
            rules.add_days(dt.date(2027,12,20),30,'calendar_roll')
        # Plain calendar days never depend on the production calendar.
        self.assertEqual(rules.add_days(dt.date(2027,12,30),5,'calendar'),dt.date(2028,1,4))

    def test_historical_control_does_not_claim_verified_legal_violation(self):
        d=document()
        d['document_date']='2025-10-31'
        a=self.assessment(d)
        self.assertTrue(a['due_date'])
        self.assertIsNone(a['statutory_due_date'])
        self.assertIn(2025,a['calendar_years'])
        self.assertTrue(any('Историческая' in issue for issue in a['issues']))

    def test_last_day_then_overdue(self):
        a = self.assessment()
        self.assertEqual(rules.runtime(a,dt.date(2026,9,15))['status'],'due_today')
        self.assertEqual(rules.runtime(a,dt.date(2026,9,16))['status'],'control_overdue')
        self.assertEqual(rules.runtime(a,dt.date(2026,9,8))['status'],'due_soon')

    def test_terminal_beats_expired_date(self):
        for status in rules.TERMINAL:
            self.assertEqual(rules.runtime(self.assessment(deadline_status=status),dt.date(2026,10,1))['status'],'resolved')

    def test_partial_answer_does_not_close(self):
        for status in ('interim_response_received','partially_resolved_awaiting_formal_response','awaiting_response'):
            self.assertEqual(rules.runtime(self.assessment(deadline_status=status),dt.date(2026,10,1))['status'],'control_overdue')

    def test_unknown_court_motion_never_gets_thirty_days(self):
        a = self.assessment(document(deadline_rule='court_motion'))
        self.assertFalse(a['due_date'])
        self.assertTrue(a['requires_rule'])
        self.assertEqual(rules.runtime(a)['status'],'needs_review')

    def test_authorized_fourteen_day_fallback_keeps_external_rule_unconfirmed(self):
        policy = {**POLICY, 'fallback_internal_control': {
            'days': 14, 'unit': 'calendar',
            'basis': 'User instruction of 2026-09-22',
        }}
        a = rules.assess({'deadline_id': 'D'}, document(deadline_rule='court_motion'), {'DOC-A'}, policy)
        self.assertEqual(a['rule_id'], 'internal_control')
        self.assertEqual(a['due_date'], '2026-09-15')
        self.assertFalse(a['requires_rule'])
        self.assertTrue(a['external_rule_review_required'])
        self.assertEqual(a['external_rule_id'], 'court_motion')
        self.assertEqual(a['control_deadline_basis'], 'internal_fallback')

    def test_unconfirmed_external_rule_uses_authorized_internal_control(self):
        policy = {**POLICY, 'fallback_internal_control': {'days': 14, 'unit': 'calendar'}}
        a = rules.assess({'deadline_id': 'D'}, document(), {'DOC-A'}, policy)
        self.assertEqual(a['rule_id'], 'internal_control')
        self.assertEqual(a['external_rule_id'], 'fssp_complaint')
        self.assertEqual(a['external_rule_status'], 'needs_verification')
        self.assertEqual(a['due_date'], '2026-09-15')

    def test_confirmed_external_rule_uses_legal_trigger_with_evidence(self):
        policy = {**POLICY, 'fallback_internal_control': {'days': 14, 'unit': 'calendar'}}
        d = document(deadline_rule_reviewed=True, deadline_exceptions_checked=True,
                     deadline_legal_trigger_date='2026-09-03', deadline_legal_trigger_evidence='PROOF')
        a = rules.assess({'deadline_id': 'D'}, d, {'DOC-A', 'PROOF'}, policy)
        self.assertEqual(a['rule_id'], 'fssp_complaint')
        self.assertEqual(a['external_rule_status'], 'confirmed')
        self.assertEqual(a['due_date'], '2026-09-17')

    def test_fallback_does_not_invent_a_date(self):
        policy = {**POLICY, 'fallback_internal_control': {'days': 14, 'unit': 'calendar'}}
        d = document(deadline_rule='review')
        d['document_date'] = 'not_indicated'
        a = rules.assess({'deadline_id': 'D'}, d, {'DOC-A'}, policy)
        self.assertFalse(a['due_date'])
        self.assertTrue(a['requires_rule'])
        self.assertFalse(a['fallback_used'])

    def test_old_calendar_day_fallback_requires_source_date_review(self):
        policy = {**POLICY, 'fallback_internal_control': {'days': 14, 'unit': 'calendar'}}
        d = document(deadline_rule='review')
        d['document_date'] = '2022-12-07'
        a = rules.assess({'deadline_id': 'D'}, d, {'DOC-A'}, policy)
        self.assertFalse(a['due_date'])
        self.assertTrue(a['requires_rule'])
        self.assertTrue(a['source_date_review_required'])
        d['deadline_date_verified'] = True
        a = rules.assess({'deadline_id': 'D'}, d, {'DOC-A'}, policy)
        self.assertEqual(a['due_date'], '2022-12-21')
        self.assertFalse(a['requires_rule'])

    def test_source_variant_warning_is_preserved_in_assessment(self):
        a=self.assessment(document(deadline_review_note='Возможный файловый вариант другой карточки'))
        self.assertIn('Возможный файловый вариант другой карточки',a['issues'])

    def test_fssp_special_termination_not_generic_ten_days(self):
        d=document()
        d.update(semantic_role='enforcement_termination_motion',document_kind='ходатайство',document_date='2025-06-04')
        a=self.assessment(d)
        self.assertEqual(a['rule_id'],'fssp_suspend_terminate')
        self.assertEqual(a['due_date'],'2025-06-09')
        self.assertIsNone(a['statutory_due_date'])
        for semantic in ['enforcement_ending_motion','enforcement_resumption_motion','petition']:
            d['semantic_role']=semantic
            self.assertNotEqual(self.assessment(d)['rule_id'],'fssp_suspend_terminate')

    def test_specific_debt_recalculation_semantics_use_motion_rule(self):
        for semantic in ['petition_for_debt_recalculation','enforcement_debt_recalculation_motion']:
            d=document()
            d['semantic_role']=semantic
            self.assertEqual(self.assessment(d)['rule_id'],'fssp_motion')

    def test_bailiffs_are_not_misidentified_as_a_court_by_word_stem(self):
        d=document()
        d.update(document_kind='ходатайство',semantic_role='petition')
        for target in ['Образцовое отделение судебных приставов ГУФССП России по Тестовой области','Управление Судебного департамента в городе Тестограде']:
            d['target_authority']=target
            self.assertEqual(rules.classify(d)[0],'review')
        for target in ['Опытный районный суд города Тестограда','Председателю Тестоградского городского суда']:
            d['target_authority']=target
            self.assertEqual(rules.classify(d)[0],'court_motion')

    def test_corrected_nonfiling_roles_do_not_create_response_controls(self):
        for kind,role in [('доказательственный_материал','приложение'),('ответ_суда','входящий_ответ'),('уведомление','входящее_уведомление'),('определение','судебный_акт'),('техническая_квитанция','подтверждение_подачи'),('заявление','шаблон')]:
            d=document()
            d.update(document_kind=kind,procedural_role=role)
            self.assertEqual(rules.compile_controls([],[d],[],POLICY)[0],[])
        d=document()
        d.update(document_kind='возражения_на_апелляционную_жалобу',semantic_role='',target_authority='Московский городской суд')
        controls,a=rules.compile_controls([],[d],[],POLICY)
        self.assertEqual(len(controls),1)
        self.assertTrue(a[controls[0]['deadline_id']]['requires_rule'])

    def test_special_procedures_not_general_appeals(self):
        for extra in ({'title':'Жалоба в порядке УПК'},{'target_authority':'Квалификационная коллегия судей'}):
            self.assertEqual(rules.classify(document(**extra), {'deadline_type':'обращение_59фз'})[0],'review')

    def test_prosecutor_and_explicit_acceptance(self):
        self.assertEqual(rules.classify(document(target_authority='Прокуратура'), {'deadline_type':'обращение_59фз'})[0],'prosecutor_general')
        for code,n in [('gpk',5),('kas',3)]:
            a=self.assessment(document(court_procedure=code,deadline_stage='acceptance'))
            self.assertEqual(a['rule_id'],code+'_acceptance')
            self.assertEqual(a['due_date'],rules.add_days(dt.date(2026,9,1),n,'working').isoformat())

    def test_unverified_year_fails_closed(self):
        d=document()
        d['document_date']='2022-12-31'
        self.assertFalse(self.assessment(d)['due_date'])
        d['document_date']='2027-12-30'
        a=self.assessment(d)
        self.assertFalse(a['due_date'])
        self.assertTrue(any('Календарь' in i and 'не проверен' in i for i in a['issues']))

    def test_kas_separate_protection_next_workday_from_filing(self):
        d=document(court_procedure='kas',deadline_stage='preliminary_protection_separate')
        d['document_date']='2026-04-10'
        a=self.assessment(d,control_date='2026-05-10')
        self.assertEqual(a['rule_id'],'kas_preliminary_protection')
        self.assertEqual(a['due_date'],'2026-04-13')
        self.assertEqual(a['registry_control_date'],'2026-05-10')
        self.assertIsNone(a['statutory_due_date'])
        self.assertEqual(rules.runtime(a,dt.date(2026,4,13))['status'],'due_today')
        self.assertEqual(rules.runtime(a,dt.date(2026,4,14))['status'],'control_overdue')
        self.assertTrue(any('недостатков' in issue for issue in a['issues']))

    def test_protection_does_not_spill_into_embedded_or_other_code_motions(self):
        for procedure,stage in [('kas','preliminary_protection_embedded'),('gpk','preliminary_protection_separate'),('kas','')]:
            d=document(court_procedure=procedure,deadline_stage=stage)
            d.update(document_kind='ходатайство',semantic_role='court_motion',title='Предварительная защита')
            self.assertEqual(self.assessment(d)['rule_id'],'court_motion')
            self.assertFalse(self.assessment(d)['due_date'])

    def test_extension_requires_evidence_and_valid_rule(self):
        self.assertFalse(self.assessment(document(deadline_extension_days=10,deadline_extension_evidence='PROOF'))['estimate_date'])
        d=document(deadline_rule='general_59',deadline_extension_days='10',deadline_extension_evidence='PROOF')
        self.assertEqual(self.assessment(d)['due_date'],'2026-10-11')
        d['deadline_extension_evidence']='missing'
        self.assertFalse(self.assessment(d)['due_date'])
        d['deadline_extension_days']=31
        d['deadline_extension_evidence']='PROOF'
        self.assertFalse(self.assessment(d)['due_date'])

    def test_kas_acceleration_not_generic_chair_appeal(self):
        d=document(court_procedure='kas',deadline_stage='acceleration')
        d.update(document_kind='заявление',semantic_role='case_acceleration_request',document_date='2026-04-11')
        a=self.assessment(d)
        self.assertEqual(a['rule_id'],'kas_acceleration')
        self.assertEqual(a['due_date'],'2026-04-13')
        self.assertIsNone(a['statutory_due_date'])
        self.assertEqual(rules.runtime(a,dt.date(2026,4,14))['status'],'control_overdue')
        for procedure in ['gpk','apk','']:
            d['court_procedure']=procedure
            self.assertNotEqual(self.assessment(d)['rule_id'],'kas_acceleration')

    def test_review_override_for_mixed_prosecutor_request(self):
        d=document(deadline_rule='review',target_authority='Прокуратура г. Тестограда')
        a=self.assessment(d,deadline_type='обращение_59фз')
        self.assertEqual(a['rule_id'],'review')
        self.assertFalse(a['due_date'])

    def test_missing_auto_date_does_not_reuse_accounting_date(self):
        d=document()
        d.update(document_date='not_indicated',accounting_date='1992-01-17')
        controls,a=rules.compile_controls([],[d],[],POLICY)
        self.assertEqual(controls[0]['filing_date'],'')
        self.assertIsNone(a[controls[0]['deadline_id']]['trigger_date'])

    def test_suspension_and_fixed_date(self):
        a=self.assessment(document(deadline_suspended='true',deadline_suspension_evidence='PROOF'),control_date='2026-01-01')
        self.assertEqual(rules.runtime(a)['status'],'suspended')
        d=document(deadline_rule='court_fixed',court_due_date='2026-10-15',court_due_evidence='PROOF')
        self.assertEqual(self.assessment(d)['due_date'],'2026-10-15')
        d['court_due_evidence']='missing'
        self.assertFalse(self.assessment(d)['due_date'])

    def test_compile_idempotent_source_preserving_and_no_duplicates(self):
        ds=[{'deadline_id':'D','document_ids':['DOC-A'],'control_date':'2026-09-30'}]
        docs=[document()]
        before=copy.deepcopy((ds,docs))
        first=rules.compile_controls(ds,docs,[],POLICY)
        self.assertEqual(first,rules.compile_controls(ds,docs,[],POLICY))
        self.assertEqual((ds,docs),before)
        self.assertEqual(len(first[0]),1)
        self.assertEqual(first[0][0]['control_date'],'2026-09-30')

    def test_auto_identity_and_candidate_response_not_terminal(self):
        controls,assessments=rules.compile_controls([], [document(),{'document_id':'RESPONSE'}], [{'relation_type':'responds_to','target':'DOC-A','source':'RESPONSE'}], POLICY)
        self.assertEqual(controls[0]['deadline_id'],'DL-AUTO-DOC-A')
        a=assessments[controls[0]['deadline_id']]
        self.assertTrue(a['response_candidate'])
        self.assertEqual(a['response_candidate_ids'],['RESPONSE'])
        self.assertEqual(rules.runtime(a,dt.date(2026,10,1))['status'],'control_overdue')

    def test_not_filed_and_incoming_not_automatically_controlled(self):
        d=document(current_status='not_filed')
        self.assertEqual(rules.compile_controls([], [d], [], POLICY)[0],[])
        d=document()
        d['procedural_role']='входящий'
        self.assertEqual(rules.compile_controls([], [d], [], POLICY)[0],[])
        c,a=rules.compile_controls([{'deadline_id':'D','document_ids':['DOC-A'],'deadline_type':'фссп_жалоба','filing_date':'2026-08-01'}],[d],[],POLICY)
        self.assertEqual(a['D']['trigger_date'],'2026-08-01')

    def test_existing_answer_mark_in_snapshot_is_not_reopened_by_auto_creation(self):
        for status in rules.SOURCE_RESPONSES:
            controls,a=rules.compile_controls([],[document(current_status=status)],[],POLICY)
            self.assertEqual(controls[0]['deadline_status'],'response_received')
            self.assertEqual(rules.runtime(a[controls[0]['deadline_id']],dt.date(2026,10,1))['status'],'resolved')

    def test_journal_identity_retained_after_curated_control_added(self):
        ds=[{'deadline_id':'D','document_ids':['DOC-A']}]
        c,a=rules.compile_controls(ds,[document()],[],POLICY,[{'action_id':'ACT-DEADLINE-DL-AUTO-DOC-A'}])
        self.assertEqual(len(c),2)
        self.assertEqual(rules.runtime(a['DL-AUTO-DOC-A'])['status'],'superseded')

    def test_disabled_and_invalid_policy(self):
        self.assertEqual(rules.compile_controls([], [document()], [], {}),([],{}))
        with self.assertRaises(ValueError):
            rules.compile_controls([], [document()], [], {'enabled':True})

    def test_confirmed_filing_only_clock_assumes_nothing(self):
        policy={**POLICY,'clock':'confirmed_filing_only',
                'fallback_internal_control':{'days':14,'unit':'calendar'}}
        a=rules.assess({'deadline_id':'D'},document(),{'DOC-A','PROOF'},policy)
        self.assertFalse(a['due_date'])
        self.assertIsNone(a['trigger_date'])
        self.assertEqual(a['source_date_status'],'missing')
        self.assertTrue(any('Подача не подтверждена' in i for i in a['issues']))
        # A presumed filing does not start the neutral clock...
        a=rules.assess({'deadline_id':'D','filing_status':'presumed','filing_date':'2026-09-01'},
                       document(),{'DOC-A','PROOF'},policy)
        self.assertFalse(a['due_date'])
        # ...a confirmed filing or an explicit override does.
        a=rules.assess({'deadline_id':'D','filing_status':'confirmed','filing_date':'2026-09-02'},
                       document(),{'DOC-A','PROOF'},policy)
        self.assertEqual(a['due_date'],'2026-09-16')
        self.assertEqual(a['source_date_status'],'filing_date_confirmed')
        a=rules.assess({'deadline_id':'D','filing_date_override':'2026-09-03'},
                       document(),{'DOC-A','PROOF'},policy)
        self.assertEqual(a['due_date'],'2026-09-17')

    def test_confirmed_filing_only_generated_controls_are_unknown(self):
        policy={**POLICY,'clock':'confirmed_filing_only'}
        controls,assessments=rules.compile_controls([],[document()],[],policy)
        self.assertEqual(controls[0]['filing_status'],'unknown')
        self.assertEqual(controls[0]['filing_date'],'')
        self.assertFalse(assessments['DL-AUTO-DOC-A']['due_date'])
        controls,_=rules.compile_controls([],[document(filing_date_override='2026-09-03')],[],policy)
        self.assertEqual(controls[0]['filing_date'],'2026-09-03')

    def test_rejected_relation_is_not_a_response_candidate(self):
        docs=[document(),dict(document_id='DOC-B',document_date='2026-09-05',procedural_role='входящий',document_kind='ответ')]
        for status,expected in [('confirmed',['DOC-B']),('candidate_review',['DOC-B']),
                                ('rejected_false_positive',[]),('rejected',[])]:
            relation={'relation_type':'responds_to','source':'DOC-B','target':'DOC-A','status':status}
            _,assessments=rules.compile_controls([],docs,[relation],POLICY)
            self.assertEqual(assessments['DL-AUTO-DOC-A'].get('response_candidate_ids',[]),expected,status)

    def test_unknown_clock_is_rejected(self):
        with self.assertRaises(ValueError):
            rules.compile_controls([],[document()],[],{**POLICY,'clock':'whenever'})


if __name__=='__main__':
    unittest.main()
