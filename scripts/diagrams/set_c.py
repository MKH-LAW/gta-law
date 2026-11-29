"""Supporting figures: chat loop, canon vs derived, link basis, stop rules,
review inputs, graph build, dashboard views, command order, build loop."""

from dg import Diagram


def chat_loop():
    d = Diagram(
        "chat-loop",
        "Step two: the chat loop",
        "A state document goes into a chat, the analysis is checked and repeated until it is correct, and the result is a plan and theses.",
        cw=200,
        ch=108,
        nw=164,
        nh=64,
    )
    d.node("a", 0, 0, "A state document", "", "bad")
    d.node("b", 1, 0, "Chat: ChatGPT,\nthen Claude", "", "plain")
    d.node("c", 2, 0, "Analysis", "", "agent")
    d.node("q", 3, 0, "Analysis correct?", "", "plain")
    d.node("f", 4, 0, "Plan and theses", "a sensible plan\nof action", "good")
    d.node(
        "e",
        3,
        1,
        "Another iteration",
        "check against the laws,\nlook for mistakes",
        "agent",
    )
    d.edge("a", "b")
    d.edge("b", "c")
    d.edge("c", "q")
    d.edge("q", "f", "yes")
    d.edge("q", "e", "no", frm="b", to="t")
    d.edge("e", "b", frm="l", to="b")
    return d


def canon_derived():
    d = Diagram(
        "canon-derived",
        "Canonical versus derived data",
        "Canonical files are edited and reviewed by you and the agent. Derived files are built by the tools and can be deleted and rebuilt at any time.",
        cw=210,
        ch=84,
        nw=176,
        nh=56,
    )
    d.names = {
        "good": "Canonical: edit and review",
        "plain": "Derived: delete and rebuild",
    }
    canon = [
        ("c1", 0, 0, "raw/ originals"),
        ("c2", 1, 0, "wiki/ pages"),
        ("c3", 0, 1, "deadlines.jsonl"),
        ("c4", 1, 1, "control-actions.jsonl"),
        ("c5", 0, 2, "deadline-policy.json"),
        ("c6", 1, 2, "AGENTS.md"),
    ]
    for nid, c, r, t in canon:
        d.node(nid, c, r, t, "", "good")
    d.node("d1", 3, 0, "derived/", "databases, Parquet, manifests", "plain")
    d.node("d2", 3, 1, "Full-text index", "", "plain")
    d.node("d3", 3, 2, "Extraction queue", "and OCR cache", "plain")
    d.node("d4", 3, 3, "Hindsight projection", "optional", "plain")
    d.frame(["c1", "c2", "c3", "c4", "c5", "c6"], "Canonical", pad=14)
    d.frame(["d1", "d2", "d3", "d4"], "Derived", pad=14)
    d.edge("c4", "d2", "built by the tools", frm="r", to="l")
    return d


def link_basis():
    d = Diagram(
        "link-basis",
        "A link needs a basis",
        "A shared number only creates a weak context link. A relation needs support in the text. Unclear cases go to a human, and rejected candidates stay on record.",
        cw=256,
        ch=100,
        nw=180,
        nh=62,
    )
    d.node("a", 0, 1, "Two documents share\na case number", "", "data")
    d.node("q", 1, 1, "Does the text\nsupport a relation?", "", "plain", h=64)
    d.node(
        "rel",
        2,
        0,
        "Relation recorded",
        "responds_to / challenges,\nsource and direction",
        "good",
    )
    d.node("weak", 2, 1, "Weak context link", "only a shared number", "plain")
    d.node("cand", 2, 2, "candidate_review", "a human decides", "human")
    d.node("rej", 3, 2, "Rejected", "the record stays,\nmarked as rejected", "bad")
    d.edge("a", "q")
    d.edge(
        "q",
        "rel",
        "yes",
        frm="r",
        to="l",
        mx=d.nodes["q"].x + d.nw + 16,
        lseg="last",
        ldy=-4,
    )
    d.edge("q", "weak", "no")
    d.edge(
        "q",
        "cand",
        "unclear",
        frm="r",
        to="l",
        mx=d.nodes["q"].x + d.nw + 16,
        lseg="last",
    )
    d.edge("cand", "rej", "rejected")
    xr = d.nodes["cand"].x + d.nw + 22
    d.edge(
        "cand",
        "rel",
        "confirmed",
        frm="r",
        to="r",
        fo=-14,
        via=[
            (xr, d.nodes["cand"].y + d.nh / 2 - 14),
            (xr, d.nodes["rel"].y + d.nh / 2),
        ],
        lpos=(xr + 38, d.nodes["rel"].y + d.nh / 2 + 36),
    )
    return d


def stop_conditions():
    d = Diagram(
        "stop-conditions",
        "Stop conditions at any stage",
        "Any of five situations stops the dependent step. The draft stays a draft and the owner is told exactly what is unknown. Nothing is bypassed or retried blindly.",
        cw=290,
        ch=84,
        nw=250,
        nh=58,
    )
    trig = [
        (
            "t1",
            "A portal screen differs from the playbook",
            "CAPTCHA, expired session, unknown send result",
        ),
        ("t2", "The addressee or its competence is unclear", ""),
        ("t3", "A form asks for data you said not to disclose", ""),
        ("t4", "A norm cannot be checked", "against its current edition"),
        ("t5", "A document or attachment is unreadable", "or does not match the list"),
    ]
    for i, (nid, t, s) in enumerate(trig):
        d.node(nid, 0, i, t, s, "plain", w=300, dx=-25)
    d.node(
        "stop",
        1,
        2,
        "Stop the dependent step",
        "the draft stays a draft; you are told\nexactly what is unknown",
        "bad",
        w=230,
        h=70,
        dx=18,
    )
    d.node(
        "never",
        2,
        2,
        "Never",
        "bypass a security control, change network\nor account settings, or retry blindly",
        "bad",
        w=270,
        h=70,
        dx=34,
    )
    for nid, *_ in trig:
        d.edge(nid, "stop", frm="r", to="l", mx=d.nodes["stop"].x - 24)
    d.edge("stop", "never")
    return d


def review_inputs():
    d = Diagram(
        "review-inputs",
        "What the independent self-review checks",
        "The reviewer gets the theses, the approved template, the primary documents and the draft, but not the drafter's reasoning. It checks six things and writes a report.",
        cw=240,
        ch=82,
        nw=184,
        nh=54,
    )
    ins = ["Theses", "Approved template", "Primary documents", "The draft"]
    for i, t in enumerate(ins):
        d.node(f"i{i}", 0, i, t, "", "data")
    d.node("no", 0, 4, "Not passed on", "the drafter's reasoning", "bad")
    d.node(
        "rv",
        1,
        2,
        "The reviewer",
        "another agent session or\nthe self-review skill",
        "agent",
        dy=41,
        h=64,
    )
    checks = [
        ("Norms", "exist, right part and point,\nedition on the filing date"),
        (
            "Numbers and names",
            "dates, addressees, documents\nagainst the primary source",
        ),
        ("Facts and conclusions", "'not received' is not\n'does not exist'"),
        ("Demands mirror grounds", ""),
        ("Terms and style", "no service remarks,\nno internal IDs in the text"),
        ("No recent duplicate", "same filing in the last 10 days"),
    ]
    for i, (t, s) in enumerate(checks):
        d.node(f"c{i}", 2, i, t, s, "agent", w=220)
    d.node("rp", 3, 2, "Written report", "open points go to you", "good", dy=41)
    for i in range(4):
        d.edge(f"i{i}", "rv", frm="r", to="l", mx=d.nodes["rv"].x - 24)
    d.edge("no", "rv", kind="ed", frm="r", to="l", mx=d.nodes["rv"].x - 24)
    for i in range(6):
        d.edge("rv", f"c{i}", frm="r", to="l", mx=d.nodes["c0"].x - 24)
        d.edge(f"c{i}", "rp", frm="r", to="l", mx=d.nodes["rp"].x - 24)
    return d


def graph_build():
    d = Diagram(
        "graph-build",
        "build_court_graph_registry.py: checks before the graph is written",
        "The builder compiles the canon into one SQLite graph. Contradictions stop it. Gaps are reported instead of guessed.",
        cw=250,
        ch=134,
        nw=212,
        nh=64,
    )
    d.node(
        "in",
        0,
        0,
        "Canon",
        "snapshots, REL, CHAIN, file indexes,\ndeadlines, control-actions, policy",
        "data",
    )
    d.node("cp", 1, 0, "Compile", "one SQLite graph", "agent")
    d.node("ck", 2, 0, "Checks", "contradictions?", "plain")
    d.node(
        "rp",
        3,
        0,
        "Reports, never guesses",
        "relations missing from the index,\nindex relations no snapshot uses,\nfile rows without a document,\nconflicting file rows",
        "agent",
        h=90,
    )
    d.node(
        "st",
        2,
        1,
        "Refuses to continue",
        "a REL id defined twice differently;\na journal event names an unknown\ndocument, control or chain; bad\nfiling_status or duplicate deadline_id;\nclosing without a supporting document",
        "bad",
        h=104,
        w=236,
    )
    d.node(
        "out",
        3,
        1,
        "court_graph.sqlite",
        "documents, file_variants, chains,\nrelations, evidence, deadlines,\ncontrol actions, full-text table",
        "good",
        h=78,
    )
    d.edge("in", "cp")
    d.edge("cp", "ck")
    d.edge("ck", "rp", "no")
    d.edge("ck", "st", "yes", frm="b", to="t")
    d.edge("rp", "out", frm="b", to="t")
    return d


def dashboard_views():
    d = Diagram(
        "dashboard-views",
        "The local dashboard: what it shows and what it changes",
        "A read-only JSON API feeds seven views. Only the work queue leads to a decision, and every decision needs a supporting document.",
        cw=250,
        ch=78,
        nw=214,
        nh=54,
    )
    d.node("db", 0, 3, "court_graph.sqlite", "", "data")
    d.node("api", 1, 3, "/api/dashboard.json", "read-only", "agent", w=190)
    views = [
        ("v0", "Filed documents", "and deadlines"),
        (
            "v1",
            "Work queue, 6 categories",
            "overdue, action, verify candidate,\nawaiting, data needed, done",
        ),
        ("v2", "Cases and chains", "timeline"),
        ("v3", "Document cards", "and originals"),
        ("v4", "Evidence search", "optional"),
        ("v5", "Completeness", "files on disk against the registry"),
        ("v6", "Links and answers", "documents without a direct response"),
    ]
    for i, (nid, t, s) in enumerate(views):
        h = 62 if "\n" in s else 54
        d.node(nid, 2, i, t, s, "good", h=h)
    d.node(
        "dc",
        3,
        1,
        "A decision",
        "confirm or reject a candidate,\ncomplete a control; each needs\na supporting document",
        "human",
        h=78,
        dx=-10,
    )
    d.edge("db", "api")
    for i in range(7):
        d.edge("api", f"v{i}", frm="r", to="l", mx=d.nodes["api"].x + 190 + 24)
    d.edge("v1", "dc", frm="r", to="l")
    return d


def command_order():
    d = Diagram(
        "command-order",
        "Order of the extraction commands",
        "Sync, recover short stubs, OCR, retry weak pages, build the local queue, then search. Every step is restartable.",
        cw=300,
        ch=104,
        nw=250,
        nh=64,
    )
    d.node(
        "c1",
        0,
        0,
        "1 source_sync sync",
        "scan sources, extract new files,\nqueue the successful reads",
    )
    d.node(
        "c2",
        1,
        0,
        "2 recover_short",
        "re-extract short stubs,\nwrite the OCR recovery list",
    )
    d.node("c3", 2, 0, "3 ocr_queue", "OCR everything on the lists,\nrestartable")
    d.node(
        "c3b", 2, 1, "3b ocr_retry_layout", "other segmentation modes\nfor weak pages"
    )
    d.node(
        "c4",
        1,
        1,
        "4 full_queue prepare",
        "map the vault's Markdown\ninto the local queue",
    )
    d.node("c5", 0, 1, "5 source_search", "exact quotes with line numbers", "good")
    for a, b in (
        ("c1", "c2"),
        ("c2", "c3"),
        ("c3", "c3b"),
        ("c3b", "c4"),
        ("c4", "c5"),
    ):
        d.edge(a, b)
    return d


def build_loop():
    d = Diagram(
        "build-loop",
        "A typical sequence for the tools",
        "Change the canon, build the graph, review candidates, and rebuild whenever the wiki changes. The derived layer is cheap to recreate.",
        cw=300,
        ch=104,
        nw=250,
        nh=64,
    )
    d.node(
        "b1",
        0,
        0,
        "1 Update the canon",
        "snapshots, registries, journals:\nthe agent, following the method",
    )
    d.node(
        "b2",
        1,
        0,
        "2 build_court_graph_registry.py",
        "fix anything it refuses",
        "agent",
        w=262,
    )
    d.node(
        "b3",
        1,
        1,
        "3 Review candidates",
        "CLI --bucket review or the dashboard:\nconfirm, reject, complete with evidence",
        "human",
    )
    d.node("b4", 0, 1, "4 Rebuild", "whenever the wiki changes", "agent")
    for a, b in (("b1", "b2"), ("b2", "b3"), ("b3", "b4"), ("b4", "b1")):
        d.edge(a, b)
    return d


ALL = [
    chat_loop,
    canon_derived,
    link_basis,
    stop_conditions,
    review_inputs,
    graph_build,
    dashboard_views,
    command_order,
    build_loop,
]
