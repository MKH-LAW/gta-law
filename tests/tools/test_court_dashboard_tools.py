#!/usr/bin/env python3
"""Tests for the local dashboard and Obsidian CLI helpers."""

from __future__ import annotations

import sqlite3
import tempfile
import unittest
from pathlib import Path


import build_court_graph_registry as graph
import court_dashboard_data as dashboard


def insert_document(
    con: sqlite3.Connection,
    document_id: str,
    *,
    procedural_role: str = "",
    document_kind: str = "",
    semantic_role: str = "",
    outcome: str = "",
    document_date: str = "2026-07-01",
    author_person: str = "",
    author_authority: str = "",
    target_authority: str = "",
    target_addressee: str = "",
    target_person: str = "",
    current_status: str = "",
    needs_review: int = 0,
    title: str = "",
) -> None:
    title = title or document_id
    con.execute(
        "INSERT OR IGNORE INTO graph_nodes(node_id, node_type, label, external_key) VALUES (?, 'document', ?, ?)",
        (document_id, title, document_id),
    )
    con.execute(
        """
        INSERT INTO documents VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            document_id,
            f"wiki/document-snapshots/{document_id}.md",
            title,
            title,
            document_kind,
            procedural_role,
            semantic_role,
            outcome,
            "",
            document_date,
            document_date,
            author_person,
            author_authority,
            target_authority,
            target_addressee,
            target_person,
            "",
            "",
            "",
            current_status,
            "confirmed",
            needs_review,
            title,
            "sha",
        ),
    )


def insert_action(
    con: sqlite3.Connection,
    action_id: str,
    *,
    track_type: str = "administrative_appeal",
    action_type: str = "await_response",
    state: str = "awaiting_response",
    title: str = "Ожидается ответ",
    due_date: str = "2026-08-01",
    basis_document_ids_json: str = "[]",
    chain_ids_json: str = "[]",
    deadline_ids_json: str = "[]",
    supporting_document_id: str = "",
    candidate_document_id: str = "",
    needs_review: int = 0,
) -> None:
    con.execute(
        """
        INSERT INTO control_actions VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            action_id,
            track_type,
            "TRACK-2026-000001",
            "STAGE-2026-000001",
            "",
            action_type,
            state,
            title,
            basis_document_ids_json,
            chain_ids_json,
            deadline_ids_json,
            supporting_document_id,
            candidate_document_id,
            due_date,
            "В документе",
            "Образцов Иван Петрович",
            "ФССП",
            "",
            "",
            "",
            needs_review,
            "2026-07-30T00:00:00+00:00",
            "",
        ),
    )


class CourtDashboardToolsTest(unittest.TestCase):
    def test_payload_flags_overdue_deadlines_and_open_outgoing_candidate(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            db_path = root / "court_graph.sqlite"
            con = sqlite3.connect(db_path)
            try:
                graph.create_schema(con)
                for doc_id, role, kind, date, title in [
                    (
                        "DOC-2026-000001",
                        "исходящий_документ",
                        "жалоба",
                        "2026-07-01",
                        "Жалоба на постановление",
                    ),
                    (
                        "DOC-2026-000002",
                        "входящий_ответ",
                        "жалоба",
                        "2026-07-10",
                        "Информационный ответ по жалобе",
                    ),
                ]:
                    graph.add_node(con, doc_id, "document", doc_id, doc_id)
                    con.execute(
                        """
                        INSERT INTO documents VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            doc_id,
                            f"wiki/document-snapshots/{doc_id}.md",
                            title,
                            title,
                            kind,
                            role,
                            "",
                            "",
                            "",
                            date,
                            date,
                            "",
                            "частное лицо" if role.startswith("исходящий") else "ФССП",
                            "ФССП" if role.startswith("исходящий") else "частное лицо",
                            "",
                            "",
                            "",
                            "",
                            "",
                            "filed" if role.startswith("исходящий") else "received",
                            "confirmed",
                            0,
                            title,
                            "sha",
                        ),
                    )
                con.execute(
                    "INSERT INTO chains VALUES (?, ?, ?, ?, ?, ?, ?)",
                    (
                        "CHAIN-2026-000001",
                        "Тестовая цепочка",
                        "test",
                        "",
                        "",
                        "active",
                        "review",
                    ),
                )
                con.execute(
                    "INSERT INTO chain_members VALUES (?, ?)",
                    ("CHAIN-2026-000001", "DOC-2026-000001"),
                )
                con.execute(
                    "INSERT INTO chain_members VALUES (?, ?)",
                    ("CHAIN-2026-000001", "DOC-2026-000002"),
                )
                con.execute(
                    "INSERT INTO relations VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    (
                        "REL-2026-000001",
                        "DOC-2026-000001",
                        "DOC-2026-000002",
                        "challenges",
                        "CHAIN-2026-000001",
                        "",
                        "confirmed",
                        "confirmed",
                        "direct",
                        "wiki/rel.md",
                        1,
                    ),
                )
                con.execute(
                    "INSERT INTO relation_evidence VALUES (?, ?, ?, ?)",
                    ("REL-2026-000001", "direct", "wiki/rel.md", 1),
                )
                con.execute(
                    "INSERT INTO deadlines VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    (
                        "DL-2026-000001",
                        "Контроль ответа",
                        '["DOC-2026-000001"]',
                        '["CHAIN-2026-000001"]',
                        "фссп_жалоба",
                        "awaiting_response",
                        "presumed",
                        "2026-07-01",
                        "",
                        "2026-07-15",
                        "",
                        "ФССП",
                        "",
                        "Проверить ответ",
                        "pending",
                        "",
                        0,
                        "registry/deadlines.jsonl",
                    ),
                )
                con.commit()
            finally:
                con.close()

            payload = dashboard.build_dashboard_payload(
                root, db_path, today="2026-07-29"
            )

        self.assertEqual(payload["stats"]["overdue_deadlines"], 1)
        self.assertEqual(payload["stats"]["relations"], 1)
        self.assertEqual(
            payload["deadlines"]["overdue"][0]["deadline_id"], "DL-2026-000001"
        )
        self.assertEqual(
            payload["open_loops"]["outgoing_without_direct_response"][0]["document_id"],
            "DOC-2026-000001",
        )
        self.assertNotIn(
            "DOC-2026-000002",
            {
                item["document_id"]
                for item in payload["open_loops"]["outgoing_without_direct_response"]
            },
        )
        self.assertEqual(payload["relations"][0]["source_node_id"], "DOC-2026-000001")
        outgoing = next(
            item
            for item in payload["documents"]
            if item["document_id"] == "DOC-2026-000001"
        )
        self.assertEqual(outgoing["display_date"], "2026-07-01")
        self.assertEqual(outgoing["from_label"], "частное лицо")
        self.assertEqual(outgoing["to_label"], "ФССП")
        self.assertEqual(outgoing["short_title"], "Жалоба на постановление")

        # "separate scale per dimension" regression: an overdue OUTGOING document
        # must show info-toned outcome, not have deadline urgency override its color.
        self.assertEqual(outgoing["direction"], "out")
        self.assertEqual(outgoing["outcome_tone"], "info")
        self.assertEqual(outgoing["counterparty_label"], "ФССП")
        self.assertEqual(outgoing["deadline_severity"], "urgent")
        self.assertEqual(
            outgoing["deadline_severity_reason"],
            "Есть активный контрольный срок в прошлом",
        )
        self.assertEqual(outgoing["deadline_chain_id"], "CHAIN-2026-000001")
        self.assertTrue(outgoing["appeal_flag"])
        self.assertEqual(
            outgoing["appeal_details"],
            [
                {
                    "doc_id": "DOC-2026-000002",
                    "direction": "challenges",
                    "title": "DOC-2026-000002",
                    "chain_id": "CHAIN-2026-000001",
                }
            ],
        )

        incoming = next(
            item
            for item in payload["documents"]
            if item["document_id"] == "DOC-2026-000002"
        )
        self.assertEqual(incoming["direction"], "in")
        self.assertEqual(incoming["outcome_tone"], "info")
        self.assertEqual(incoming["counterparty_label"], "ФССП")
        self.assertIsNone(incoming["deadline_severity"])
        self.assertTrue(incoming["appeal_flag"])
        self.assertEqual(
            incoming["appeal_details"],
            [
                {
                    "doc_id": "DOC-2026-000001",
                    "direction": "challenged_by",
                    "title": "DOC-2026-000001",
                    "chain_id": "CHAIN-2026-000001",
                }
            ],
        )

        for field in ("status_label", "status_class", "status_reason"):
            self.assertNotIn(field, outgoing)

        self.assertTrue(
            payload["chains"][0]["display_name"].startswith("Тестовая цепочка")
        )
        self.assertIn("actions", payload)

        chain_member = next(
            item
            for item in payload["chain_members"]
            if item["document_id"] == "DOC-2026-000001"
        )
        self.assertEqual(
            chain_member["obsidian_uri"],
            dashboard.obsidian_uri(
                root.name, "wiki/document-snapshots/DOC-2026-000001.md"
            ),
        )

    def test_action_queue_orders_overdue_before_due_soon_and_review(self) -> None:
        con = sqlite3.connect(":memory:")
        con.row_factory = sqlite3.Row
        try:
            graph.create_schema(con)
            insert_action(con, "ACT-2026-000001", due_date="2026-08-02", needs_review=1)
            insert_action(con, "ACT-2026-000002", due_date="2026-07-31")
            insert_action(con, "ACT-2026-000003", due_date="2026-07-01")
            fetched = dashboard.fetch_actions(con, today="2026-07-30")
        finally:
            con.close()
        self.assertEqual(
            [row["action_id"] for row in fetched[:3]],
            ["ACT-2026-000003", "ACT-2026-000002", "ACT-2026-000001"],
        )

    def test_candidate_response_does_not_close_action(self) -> None:
        con = sqlite3.connect(":memory:")
        con.row_factory = sqlite3.Row
        try:
            graph.create_schema(con)
            insert_action(
                con,
                "ACT-2026-000001",
                state="candidate_response_review",
                candidate_document_id="DOC-2026-000002",
            )
            action = dashboard.fetch_actions(con, today="2026-07-30")[0]
        finally:
            con.close()
        self.assertEqual(action["display_state"], "candidate_response_review")
        self.assertEqual(action["queue_bucket"], "requires_action")
        self.assertEqual(action["action_reason"], "verify_candidate_response")

    def test_court_deficiency_stage_requires_action(self) -> None:
        con = sqlite3.connect(":memory:")
        con.row_factory = sqlite3.Row
        try:
            graph.create_schema(con)
            insert_action(
                con,
                "ACT-2026-000001",
                track_type="court_proceeding",
                action_type="cure_deficiencies",
                state="needs_action",
                basis_document_ids_json='["DOC-2026-000002"]',
            )
            action = dashboard.fetch_actions(con, today="2026-07-30")[0]
        finally:
            con.close()
        self.assertEqual(action["action_type"], "cure_deficiencies")
        self.assertEqual(action["track_type"], "court_proceeding")
        self.assertEqual(action["queue_bucket"], "requires_action")

    def test_confirmed_response_moves_to_decision_not_completed(self) -> None:
        con = sqlite3.connect(":memory:")
        con.row_factory = sqlite3.Row
        try:
            graph.create_schema(con)
            insert_action(
                con,
                "ACT-2026-000001",
                state="needs_decision",
                supporting_document_id="DOC-2026-000002",
            )
            action = dashboard.fetch_actions(con, today="2026-07-30")[0]
        finally:
            con.close()
        self.assertEqual(action["display_state"], "needs_decision")
        self.assertNotEqual(action["queue_bucket"], "completed")
        self.assertEqual(action["action_reason"], "assess_confirmed_response")

    def test_planned_court_appeal_is_not_shown_as_filed(self) -> None:
        con = sqlite3.connect(":memory:")
        con.row_factory = sqlite3.Row
        try:
            graph.create_schema(con)
            insert_action(
                con,
                "ACT-2026-000001",
                track_type="court_proceeding",
                action_type="file_appeal",
                state="planned",
                supporting_document_id="",
            )
            action = dashboard.fetch_actions(con, today="2026-07-30")[0]
        finally:
            con.close()
        self.assertEqual(action["action_type"], "file_appeal")
        self.assertEqual(action["state"], "planned")
        self.assertEqual(action["work_category"], "needs_data")
        self.assertEqual(action["supporting_document_id"], "")

    def test_document_direction_from_procedural_role(self) -> None:
        self.assertEqual(
            dashboard.document_direction({"procedural_role": "входящий_ответ"}), "in"
        )
        self.assertEqual(
            dashboard.document_direction({"procedural_role": "исходящий_документ"}),
            "out",
        )
        self.assertEqual(
            dashboard.document_direction({"procedural_role": "приложение"}), "neutral"
        )
        self.assertEqual(
            dashboard.document_direction({"procedural_role": ""}), "neutral"
        )

    def test_document_outcome_tone_outgoing_is_always_info(self) -> None:
        self.assertEqual(
            dashboard.document_outcome_tone({"outcome": "denied"}, "out"), "info"
        )

    def test_document_outcome_tone_neutral_direction_is_always_neutral(self) -> None:
        self.assertEqual(
            dashboard.document_outcome_tone({"outcome": "granted"}, "neutral"),
            "neutral",
        )

    def test_document_outcome_tone_incoming_denied_is_bad(self) -> None:
        row = {
            "document_kind": "ответ",
            "outcome": "denied",
            "semantic_role": "",
            "current_status": "",
        }
        self.assertEqual(dashboard.document_outcome_tone(row, "in"), "bad")

    def test_document_outcome_tone_incoming_granted_is_ok(self) -> None:
        row = {
            "document_kind": "ответ",
            "outcome": "granted",
            "semantic_role": "",
            "current_status": "",
        }
        self.assertEqual(dashboard.document_outcome_tone(row, "in"), "ok")

    def test_document_outcome_tone_incoming_non_substantive_is_neutral(self) -> None:
        row = {
            "document_kind": "",
            "outcome": "",
            "semantic_role": "non_substantive_response",
            "current_status": "",
        }
        self.assertEqual(dashboard.document_outcome_tone(row, "in"), "neutral")

    def test_document_outcome_tone_incoming_act_without_verdict_is_info(self) -> None:
        row = {
            "document_kind": "постановление",
            "outcome": "",
            "semantic_role": "enforcement_act",
            "current_status": "",
        }
        self.assertEqual(dashboard.document_outcome_tone(row, "in"), "info")

    def test_document_outcome_tone_incoming_generic_response_is_ok(self) -> None:
        row = {
            "document_kind": "ответ",
            "outcome": "",
            "semantic_role": "",
            "current_status": "",
        }
        self.assertEqual(dashboard.document_outcome_tone(row, "in"), "ok")

    def test_document_outcome_tone_incoming_generic_act_falls_back_to_info(
        self,
    ) -> None:
        row = {
            "document_kind": "акт",
            "outcome": "",
            "semantic_role": "",
            "current_status": "",
        }
        self.assertEqual(dashboard.document_outcome_tone(row, "in"), "info")

    def test_deadline_severity_no_deadlines_returns_none(self) -> None:
        result = dashboard.deadline_severity([])
        self.assertIsNone(result["severity"])

    def test_deadline_severity_needs_review_is_urgent(self) -> None:
        result = dashboard.deadline_severity(
            [
                {
                    "needs_review": 1,
                    "days_delta": 30,
                    "deadline_status": "pending",
                    "chain_ids": ["CHAIN-2026-000001"],
                }
            ]
        )
        self.assertEqual(result["severity"], "urgent")
        self.assertEqual(result["chain_id"], "CHAIN-2026-000001")

    def test_deadline_severity_overdue_is_urgent(self) -> None:
        result = dashboard.deadline_severity(
            [
                {
                    "needs_review": 0,
                    "days_delta": -3,
                    "deadline_status": "overdue",
                    "chain_ids": [],
                }
            ]
        )
        self.assertEqual(result["severity"], "urgent")

    def test_deadline_severity_due_soon_is_soon(self) -> None:
        result = dashboard.deadline_severity(
            [
                {
                    "needs_review": 0,
                    "days_delta": 5,
                    "deadline_status": "pending",
                    "chain_ids": [],
                }
            ]
        )
        self.assertEqual(result["severity"], "soon")

    def test_deadline_severity_far_future_is_none(self) -> None:
        result = dashboard.deadline_severity(
            [
                {
                    "needs_review": 0,
                    "days_delta": 60,
                    "deadline_status": "pending",
                    "chain_ids": [],
                }
            ]
        )
        self.assertIsNone(result["severity"])

    def test_deadline_severity_needs_review_outranks_due_soon(self) -> None:
        result = dashboard.deadline_severity(
            [
                {
                    "needs_review": 1,
                    "days_delta": 5,
                    "deadline_status": "pending",
                    "chain_ids": [],
                }
            ]
        )
        self.assertEqual(result["severity"], "urgent")

    def test_counterparty_label_incoming_shows_sender(self) -> None:
        doc = {
            "direction": "in",
            "from_label": "ФССП",
            "to_label": "адресат не извлечён",
        }
        self.assertEqual(dashboard.counterparty_label(doc), "ФССП")

    def test_counterparty_label_outgoing_shows_recipient(self) -> None:
        doc = {
            "direction": "out",
            "from_label": "отправитель не извлечён",
            "to_label": "ФССП",
        }
        self.assertEqual(dashboard.counterparty_label(doc), "ФССП")

    def test_counterparty_label_neutral_prefers_to_label(self) -> None:
        doc = {
            "direction": "neutral",
            "from_label": "отправитель не извлечён",
            "to_label": "ГУФССП России",
        }
        self.assertEqual(dashboard.counterparty_label(doc), "ГУФССП России")

    def test_counterparty_label_neutral_falls_back_to_from_label(self) -> None:
        doc = {
            "direction": "neutral",
            "from_label": "Заявитель",
            "to_label": "адресат не извлечён",
        }
        self.assertEqual(dashboard.counterparty_label(doc), "Заявитель")

    def test_process_status_labels_court_and_fssp_documents(self) -> None:
        self.assertEqual(
            dashboard.process_status(
                {
                    "document_kind": "определение",
                    "semantic_role": "court_defect_order",
                    "outcome": "left_without_movement",
                    "current_status": "needs_cure",
                }
            )["label"],
            "Без движения",
        )
        self.assertEqual(
            dashboard.process_status(
                {
                    "document_kind": "ходатайство",
                    "semantic_role": "petition",
                    "outcome": "submitted",
                    "current_status": "registered",
                }
            )["label"],
            "Зарегистрирован",
        )
        self.assertEqual(
            dashboard.process_status(
                {
                    "document_kind": "постановление",
                    "semantic_role": "substantive_response",
                    "outcome": "denied",
                    "current_status": "received_challenged",
                }
            )["label"],
            "Обжалован",
        )

    def test_process_status_labels_common_operational_outcomes(self) -> None:
        cases = [
            ({"outcome": "answered", "current_status": ""}, "Ответ получен"),
            ({"outcome": "acknowledged_no_decision", "current_status": ""}, "Приобщен"),
            ({"outcome": "filed_or_ready", "current_status": ""}, "Готов к подаче"),
            ({"outcome": "hearing_scheduled", "current_status": ""}, "Заседание назначено"),
            ({"outcome": "private_complaint_dismissed", "current_status": ""}, "Отказано"),
            ({"outcome": "signature_valid", "current_status": ""}, "Подпись верна"),
        ]

        for row, label in cases:
            with self.subTest(label=label):
                self.assertEqual(dashboard.process_status(row)["label"], label)

    def test_facets_separate_people_from_authorities(self) -> None:
        docs = [
            {
                "kind_label": "Постановление",
                "authority_filters": ["Образцовое ОСП ГУФССП России по Тестовой области"],
                "person_filters": ["Ветров", "Образцов"],
            },
            {
                "kind_label": "Ходатайство",
                "authority_filters": ["Образцовый районный суд города Тестограда"],
                "person_filters": ["Судебнова"],
            },
        ]

        facets = dashboard.build_facets(docs)

        authority_values = {item["value"] for item in facets["authorities"]}
        person_values = {item["value"] for item in facets["people"]}
        self.assertIn("Образцовое ОСП ГУФССП России по Тестовой области", authority_values)
        self.assertIn("Ветров", person_values)
        self.assertNotIn("Ветров", authority_values)
        self.assertNotIn("Образцовый районный суд города Тестограда", person_values)

    def test_authority_filter_rejects_named_judge_addressee(self) -> None:
        self.assertFalse(dashboard.is_authority_filter("судье Судебновой А.П."))
        self.assertFalse(
            dashboard.is_authority_filter("судья Судебнова Анна Павловна")
        )
        self.assertTrue(
            dashboard.is_authority_filter("Образцовый районный суд города Тестограда")
        )

    def test_challenges_index_indexes_both_directions(self) -> None:
        relations = [
            {
                "relation_type": "challenges",
                "source_node_id": "DOC-A",
                "target_node_id": "DOC-B",
                "source_label": "Doc A",
                "target_label": "Doc B",
                "chain_id": "CHAIN-1",
            },
            {
                "relation_type": "responds_to",
                "source_node_id": "DOC-C",
                "target_node_id": "DOC-D",
                "source_label": "Doc C",
                "target_label": "Doc D",
                "chain_id": "CHAIN-2",
            },
        ]
        index = dashboard.challenges_index(relations)
        self.assertIn("DOC-A", index)
        self.assertIn("DOC-B", index)
        self.assertNotIn("DOC-C", index)

    def test_appeal_details_labels_source_as_challenges(self) -> None:
        relations = [
            {
                "relation_type": "challenges",
                "source_node_id": "DOC-A",
                "target_node_id": "DOC-B",
                "source_label": "Doc A",
                "target_label": "Doc B",
                "chain_id": "CHAIN-1",
            }
        ]
        index = dashboard.challenges_index(relations)
        details = dashboard.appeal_details("DOC-A", index)
        self.assertEqual(
            details,
            [
                {
                    "doc_id": "DOC-B",
                    "direction": "challenges",
                    "title": "Doc B",
                    "chain_id": "CHAIN-1",
                }
            ],
        )

    def test_appeal_details_labels_target_as_challenged_by(self) -> None:
        relations = [
            {
                "relation_type": "challenges",
                "source_node_id": "DOC-A",
                "target_node_id": "DOC-B",
                "source_label": "Doc A",
                "target_label": "Doc B",
                "chain_id": "CHAIN-1",
            }
        ]
        index = dashboard.challenges_index(relations)
        details = dashboard.appeal_details("DOC-B", index)
        self.assertEqual(
            details,
            [
                {
                    "doc_id": "DOC-A",
                    "direction": "challenged_by",
                    "title": "Doc A",
                    "chain_id": "CHAIN-1",
                }
            ],
        )

    def test_appeal_details_empty_for_unrelated_document(self) -> None:
        self.assertEqual(dashboard.appeal_details("DOC-Z", {}), [])

    def test_deadline_severity_varies_independently_of_outcome_tone(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            db_path = root / "court_graph.sqlite"
            con = sqlite3.connect(db_path)
            try:
                graph.create_schema(con)
                insert_document(
                    con,
                    "DOC-2026-200001",
                    procedural_role="исходящий_документ",
                    document_kind="жалоба",
                )
                insert_document(
                    con,
                    "DOC-2026-200002",
                    procedural_role="исходящий_документ",
                    document_kind="жалоба",
                )
                insert_document(
                    con,
                    "DOC-2026-200003",
                    procedural_role="исходящий_документ",
                    document_kind="жалоба",
                )
                insert_document(
                    con,
                    "DOC-2026-200004",
                    procedural_role="исходящий_документ",
                    document_kind="жалоба",
                )
                insert_document(
                    con,
                    "DOC-2026-200005",
                    procedural_role="приложение",
                    document_kind="справка",
                    target_authority="ГУФССП России",
                )
                insert_document(
                    con,
                    "DOC-2026-200006",
                    procedural_role="приложение",
                    document_kind="справка",
                    author_authority="Заявитель",
                )
                con.execute(
                    "INSERT INTO chains VALUES (?, ?, ?, ?, ?, ?, ?)",
                    (
                        "CHAIN-2026-200001",
                        "Тестовая цепочка 2",
                        "test",
                        "",
                        "",
                        "active",
                        "review",
                    ),
                )
                # soon: 10 days out from today (2026-07-29)
                con.execute(
                    "INSERT INTO deadlines VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    (
                        "DL-2026-200001",
                        "Контроль",
                        '["DOC-2026-200001"]',
                        '["CHAIN-2026-200001"]',
                        "тип",
                        "planned",
                        "presumed",
                        "",
                        "",
                        "2026-08-08",
                        "",
                        "",
                        "",
                        "",
                        "pending",
                        "",
                        0,
                        "registry/deadlines.jsonl",
                    ),
                )
                # far future: not near-term -> None
                con.execute(
                    "INSERT INTO deadlines VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    (
                        "DL-2026-200002",
                        "Контроль",
                        '["DOC-2026-200002"]',
                        "[]",
                        "тип",
                        "planned",
                        "presumed",
                        "",
                        "",
                        "2026-09-30",
                        "",
                        "",
                        "",
                        "",
                        "pending",
                        "",
                        0,
                        "registry/deadlines.jsonl",
                    ),
                )
                # needs_review outranks its own due date
                con.execute(
                    "INSERT INTO deadlines VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    (
                        "DL-2026-200003",
                        "Контроль",
                        '["DOC-2026-200003"]',
                        "[]",
                        "тип",
                        "planned",
                        "presumed",
                        "",
                        "",
                        "2026-08-20",
                        "",
                        "",
                        "",
                        "",
                        "pending",
                        "",
                        1,
                        "registry/deadlines.jsonl",
                    ),
                )
                con.commit()
            finally:
                con.close()

            payload = dashboard.build_dashboard_payload(
                root, db_path, today="2026-07-29"
            )

        docs = {item["document_id"]: item for item in payload["documents"]}
        self.assertEqual(docs["DOC-2026-200001"]["deadline_severity"], "soon")
        self.assertEqual(
            docs["DOC-2026-200001"]["deadline_chain_id"], "CHAIN-2026-200001"
        )
        self.assertEqual(docs["DOC-2026-200001"]["outcome_tone"], "info")
        self.assertIsNone(docs["DOC-2026-200002"]["deadline_severity"])
        self.assertEqual(docs["DOC-2026-200003"]["deadline_severity"], "urgent")
        self.assertIsNone(docs["DOC-2026-200004"]["deadline_severity"])
        self.assertEqual(docs["DOC-2026-200005"]["counterparty_label"], "ГУФССП России")
        self.assertEqual(docs["DOC-2026-200006"]["counterparty_label"], "Заявитель")

    def test_obsidian_uri_quotes_vault_and_snapshot_path(self) -> None:
        uri = dashboard.obsidian_uri(
            "TEST VAULT", "wiki/document-snapshots/DOC-2026-000001.md"
        )

        self.assertEqual(
            uri,
            "obsidian://open?vault=TEST%20VAULT&file=wiki/document-snapshots/DOC-2026-000001.md",
        )

    def test_extract_source_file_path_reads_primary_source_path_line(self) -> None:
        markdown = (
            "- `FILE-2026-000048`: pdf, source_pdf, `raw/court-documents/a/b.pdf`\n"
            "- primary_source_variant: `FILE-2026-000048`\n"
            "- primary_source_path: `raw/court-documents/a/b.pdf`\n"
        )
        self.assertEqual(
            dashboard.extract_source_file_path(markdown),
            "raw/court-documents/a/b.pdf",
        )

    def test_extract_source_file_path_treats_unknown_as_absent(self) -> None:
        markdown = "- primary_source_path: `unknown`\n"
        self.assertIsNone(dashboard.extract_source_file_path(markdown))

    def test_extract_source_file_path_returns_none_when_line_missing(self) -> None:
        self.assertIsNone(dashboard.extract_source_file_path("# just a note\n"))


if __name__ == "__main__":
    unittest.main()
