#!/usr/bin/env python3
"""Tests for the operational control-action journal."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path


import court_control_actions as actions


class ControlActionJournalTest(unittest.TestCase):
    def test_reopened_control_does_not_keep_a_closing_response_projection(self):
        action=actions.default_action({'deadline_id':'D'})
        action.update(state='completed',supporting_document_id='DOC-OLD',candidate_document_id='DOC-CANDIDATE')
        actions.apply_event(action,{'event_type':'reopened','event_id':'E','state':'awaiting_response'})
        self.assertEqual(action['state'],'awaiting_response')
        self.assertEqual(action['supporting_document_id'],'')
        self.assertEqual(action['candidate_document_id'],'')

    def test_folds_candidate_then_confirmed_response(self) -> None:
        events = [
            actions.normalize_event(
                {
                    "event_id": "ACTEV-2026-000001",
                    "action_id": "ACT-2026-000001",
                    "event_type": "created",
                    "recorded_at": "2026-07-30T00:00:00+00:00",
                    "recorded_by": "test",
                    "track_type": "administrative_appeal",
                    "track_id": "TRACK-2026-000001",
                    "stage_id": "STAGE-2026-000001",
                    "action_type": "await_response",
                    "state": "awaiting_response",
                    "title": "Ожидается ответ",
                    "basis_document_ids": ["DOC-2026-000001"],
                }
            ),
            actions.normalize_event(
                {
                    "event_id": "ACTEV-2026-000002",
                    "action_id": "ACT-2026-000001",
                    "event_type": "candidate_linked",
                    "recorded_at": "2026-07-30T01:00:00+00:00",
                    "recorded_by": "test",
                    "candidate_document_id": "DOC-2026-000002",
                }
            ),
            actions.normalize_event(
                {
                    "event_id": "ACTEV-2026-000003",
                    "action_id": "ACT-2026-000001",
                    "event_type": "response_confirmed",
                    "recorded_at": "2026-07-30T02:00:00+00:00",
                    "recorded_by": "test",
                    "supporting_document_id": "DOC-2026-000002",
                }
            ),
        ]
        action = actions.fold_events(events)["ACT-2026-000001"]
        self.assertEqual(action["state"], "needs_decision")
        self.assertEqual(action["supporting_document_id"], "DOC-2026-000002")

    def test_rejects_completion_without_supporting_document(self) -> None:
        with self.assertRaisesRegex(ValueError, "supporting_document_id"):
            actions.normalize_event(
                {
                    "event_id": "ACTEV-2026-000001",
                    "action_id": "ACT-2026-000001",
                    "event_type": "completed",
                    "recorded_at": "2026-07-30T00:00:00+00:00",
                    "recorded_by": "test",
                }
            )

    def test_deadline_default_uses_stable_action_id(self) -> None:
        action = actions.default_action(
            {
                "deadline_id": "DL-2026-000004",
                "title": "Контроль ответа",
                "document_ids": ["DOC-2026-000001"],
                "chain_ids": ["CHAIN-2026-000145"],
                "deadline_status": "awaiting_response",
                "control_date": "2026-08-11",
                "target_authority": "ОСП",
                "needs_review": False,
            }
        )
        self.assertEqual(action["action_id"], "ACT-DEADLINE-DL-2026-000004")

    def test_staged_append_does_not_change_canonical_journal(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            journal = Path(temp_dir) / "control-actions.jsonl"
            journal.write_text('{"event_id":"ACTEV-2026-000001"}\n', encoding="utf-8")
            staged = actions.write_staged_append(journal, {"event_id": "ACTEV-2026-000002"})
            self.assertEqual(journal.read_text(encoding="utf-8").count("\n"), 1)
            self.assertEqual(staged.read_text(encoding="utf-8").count("\n"), 2)


if __name__ == "__main__":
    unittest.main()
