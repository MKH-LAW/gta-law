"""Regressions for the approved six-category contract and audited clock bugs."""
import copy
import datetime as dt
import unittest

import court_dashboard_data as dashboard
import court_deadline_rules as rules
from test_court_deadline_rules import POLICY, document

POLICY14 = {**POLICY, 'fallback_internal_control': {'days': 14, 'unit': 'calendar'}}
TODAY = dt.date(2026, 9, 22)


class WorkClassificationTest(unittest.TestCase):
    def project(self, **kwargs):
        return dashboard.classify_work_action({'action_id': 'A', 'state': 'awaiting_response', **kwargs}, TODAY)

    def clock(self, due='2026-09-15', **kwargs):
        return dict(due_date=due, status='control_overdue', control_deadline_basis='internal_fallback', **kwargs)

    def test_candidate_never_hides_overdue(self):
        a = self.project(calculations=[self.clock(response_candidate=True, response_candidate_ids=['DOC-B'])])
        self.assertEqual(a['work_category'], 'overdue_control')
        self.assertTrue(a['has_response_candidate'])
        self.assertIn('кандидат', a['next_action'])

    def test_response_mark_without_document_needs_data(self):
        self.assertEqual(self.project(state='needs_decision')['work_category'], 'needs_data')
        self.assertEqual(self.project(state='needs_decision', supporting_document_id='DOC-B')['work_category'], 'specific_action')

    def test_completion_beats_candidate_and_overdue(self):
        self.assertEqual(self.project(state='completed', candidate_document_id='DOC-B', calculations=[self.clock()])['work_category'], 'completed')

    def test_all_calculations_considered_regardless_of_order(self):
        future = self.clock('2026-10-15')
        future['status'] = 'waiting'
        for clocks in ([future, self.clock()], [self.clock(), future]):
            self.assertEqual(self.project(calculations=clocks)['work_category'], 'overdue_control')

    def test_unconfirmed_legacy_date_is_not_overdue(self):
        a = self.clock()
        a['control_deadline_basis'] = None
        self.assertEqual(self.project(calculations=[a])['work_category'], 'needs_data')

    def test_due_today_is_waiting_not_overdue(self):
        a = self.clock('2026-09-22')
        a['status'] = 'due_today'
        self.assertEqual(self.project(calculations=[a])['work_category'], 'awaiting_response')

    def test_resolved_clock_does_not_hide_remaining_future_control(self):
        old = self.clock()
        old['status'] = 'resolved'
        future = self.clock('2026-10-15')
        future['status'] = 'waiting'
        self.assertEqual(self.project(calculations=[old, future])['work_category'], 'awaiting_response')

    def test_completion_basis_is_not_automatically_a_response(self):
        d = dict(deadline_id='D', filing_status='confirmed', deadline_status='awaiting_response', control_status='resolved')
        a = self.project(state='completed', supporting_document_id='RECEIPT', deadline_ids=['D'])
        view = dashboard.deadline_view({'all': [d]}, [a])
        self.assertEqual(view['groups']['responses'], [])
        self.assertTrue(d['view']['closed'])

    def test_partition_and_aggregate(self):
        future = self.clock('2026-10-15')
        future['status'] = 'waiting'
        actions = [self.project(calculations=[self.clock()]), self.project(state='needs_decision', supporting_document_id='B'),
                   self.project(candidate_document_id='B'), self.project(calculations=[future]), self.project(), self.project(state='completed')]
        queue = dashboard.work_queue(actions)
        self.assertEqual(len(queue['categories']), 6)
        self.assertEqual([c['count'] for c in queue['categories']], [1] * 6)
        self.assertEqual(queue['requires_action'], 3)
        self.assertEqual(queue['total'], sum(c['count'] for c in queue['categories']))


class AuditedClockRegressionTest(unittest.TestCase):
    def assess(self, d, **extra):
        return rules.assess({'deadline_id': 'D', **extra}, d, {'DOC-A', 'PROOF'}, POLICY14)

    def external(self, **extra):
        return document(deadline_rule='general_59', deadline_rule_reviewed=True, deadline_exceptions_checked=True,
                        deadline_legal_trigger_date='2026-09-05', deadline_legal_trigger_evidence='PROOF', **extra)

    def test_verified_external_extension_and_actual_trigger(self):
        a = self.assess(self.external(deadline_extension_days='30', deadline_extension_evidence='PROOF'))
        self.assertEqual(a['due_date'], '2026-11-04')
        self.assertEqual(a['statutory_due_date'], a['due_date'])
        self.assertEqual(a['trigger_date'], '2026-09-05')
        self.assertEqual(a['filing_date'], '2026-09-01')
        self.assertNotEqual(a['trigger_kind'], 'document_date_as_filing')

    def test_invalid_extensions_cannot_reuse_old_registry_date(self):
        for days, evidence in [(31, 'PROOF'), (True, 'PROOF'), (False, 'PROOF'), (30, 'MISSING')]:
            with self.subTest(days=days, evidence=evidence):
                a = self.assess(self.external(deadline_extension_days=days, deadline_extension_evidence=evidence), control_date='2020-01-01')
                self.assertFalse(a['due_date'])
                self.assertIsNone(a['statutory_due_date'])

    def test_missing_fixed_evidence_uses_internal_fallback(self):
        a = self.assess(document(deadline_rule='court_fixed'))
        self.assertEqual(a['external_rule_status'], 'needs_verification')
        self.assertEqual(a['due_date'], '2026-09-15')
        self.assertTrue(a['fallback_used'])

    def test_stale_external_rule_does_not_claim_confirmed_statutory_date(self):
        a = rules.runtime(self.assess(self.external()), dt.date(2027, 1, 1))
        self.assertIsNone(a['statutory_due_date'])
        self.assertIsNone(a['control_deadline_basis'])
        self.assertEqual(a['external_rule_status'], 'needs_verification')

    def test_calendar_fallback_never_requests_working_calendar(self):
        d = document(deadline_date_verified=True)
        d['document_date'] = '2022-12-01'
        a = self.assess(d)
        self.assertEqual(a['due_date'], '2022-12-15')
        self.assertEqual(a['sources'], [])

    def test_missing_or_unverified_source_date_does_not_reuse_legacy_date(self):
        for source_date in ('not_indicated', '2007-10-02'):
            d = document()
            d['document_date'] = source_date
            a = self.assess(d, control_date='2020-01-01')
            self.assertFalse(a['due_date'])
            self.assertEqual(a['registry_control_date'], '2020-01-01')

    def test_unproven_suspension_keeps_clock_running(self):
        a = self.assess(document(deadline_suspended=True))
        self.assertFalse(a['suspended'])
        self.assertEqual(rules.runtime(a, TODAY)['status'], 'control_overdue')
        a = self.assess(document(deadline_suspended=True, deadline_suspension_evidence='PROOF'), control_date='2020-01-01')
        self.assertTrue(a['suspended'])
        self.assertFalse(a['due_date'])

    def test_rejection_persists_and_explicit_relink_restores_only_pair(self):
        docs = [document(), {'document_id': 'PROOF'}, {'document_id': 'OTHER'}]
        relations = [dict(source=source, target='DOC-A', relation_type='responds_to') for source in ('PROOF', 'OTHER')]
        event = dict(action_id='ACT-DEADLINE-DL-AUTO-DOC-A', event_type='candidate_rejected', candidate_document_id='PROOF')
        original = copy.deepcopy((docs, relations, event))
        def result(events, rels=relations):
            return rules.compile_controls([], docs, rels, POLICY14, events)[1]['DL-AUTO-DOC-A']
        self.assertEqual(result([event])['response_candidate_ids'], ['OTHER'])
        self.assertEqual(result([event, {**event, 'event_type': 'candidate_linked'}])['response_candidate_ids'], ['OTHER', 'PROOF'])
        self.assertFalse(result([], [{**r, 'review_status': 'rejected'} for r in relations])['response_candidate'])
        self.assertEqual((docs, relations, event), original)

    def test_multiple_outgoing_documents_block_shared_clock(self):
        other = {**document(), 'document_id': 'DOC-B', 'document_date': '2026-09-03'}
        controls, assessments = rules.compile_controls([dict(deadline_id='D', document_ids=['DOC-A', 'DOC-B'], filing_date='2026-09-01')], [document(), other], [], POLICY14)
        self.assertFalse(assessments['D']['due_date'])


if __name__ == '__main__':
    unittest.main()
