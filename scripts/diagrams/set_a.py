"""Figures 01-10: story, architecture, method, process, statuses, gates."""

from dg import Diagram


def journey():
    d = Diagram(
        "01-journey",
        "How the project came about",
        "From pressure by state bodies, through lawyers and chatbots, to an automated court pipeline and published skills.",
        cw=236,
        ch=118,
        nw=204,
        nh=66,
    )
    d.node("a", 0, 0, "Pressure from state bodies", "courts and bailiffs", "bad")
    d.node("b", 1, 0, "Lawyers", "about 350k RUB per case", "plain")
    d.node("c", 2, 0, "ChatGPT, then Claude", "manual iterations in a chat", "plain")
    d.node("d", 3, 0, "Claude and Word", "documents from a template", "plain")
    d.node("e", 0, 1, "Claude Code", "agent-based work", "agent")
    d.node("f", 1, 1, "Vector database", "text, link graphs, deadlines", "agent")
    d.node("g", 2, 1, "Automated pipeline", "the court process end to end", "agent")
    d.node("h", 3, 1, "Open skills", "ready-made, take any part", "good")
    for x, y in (("a", "b"), ("b", "c"), ("c", "d")):
        d.edge(x, y)
    d.edge("d", "e", frm="b", to="t")
    for x, y in (("e", "f"), ("f", "g"), ("g", "h")):
        d.edge(x, y)
    return d


def pipeline():
    d = Diagram(
        "02-pipeline",
        "The author's automated court pipeline",
        "Documents go into a vector database, are analysed, drafted, reviewed, filed and signed, and the answers come back as new documents.",
        cw=218,
        ch=112,
        nw=186,
        nh=66,
    )
    d.node("docs", 0, 0, "Documents from\nstate bodies", "", "data")
    d.node("vdb", 1, 0, "Vector database", "text, link graphs", "agent")
    d.node("an", 2, 0, "Analysis", "find the violations", "agent")
    d.node("dr", 3, 0, "Drafting", "objections, motions, claims", "agent")
    d.node("rv", 3, 1, "Review", "agents hunt for blunders", "agent")
    d.node("fl", 2, 1, "Filing", "court sites and Gosuslugi", "agent")
    d.node("dl", 1, 1, "Download", "rulings, signed versions", "agent")
    d.node("dd", 0, 1, "Deadline control", "reminders", "agent")
    d.node("gk", 2, 2, "Gosklyuch signing", "by hand, not automated yet", "human")
    d.edge("docs", "vdb")
    d.edge("vdb", "an")
    d.edge("an", "dr")
    d.edge("dr", "rv", "attachments assembled")
    d.edge("rv", "fl")
    d.edge("fl", "dl")
    d.edge("dl", "dd")
    d.edge("dd", "docs", "answers become new documents")
    d.edge("gk", "fl", "sent for signing", kind="ed", frm="t", to="b")
    return d


def architecture():
    d = Diagram(
        "03-architecture",
        "Components and data flow",
        "Originals feed extraction and the agent. The agent writes the vault. Tools build a disposable database. The human approves and signs; once confirmed, the agent files.",
        cw=200,
        ch=112,
        nw=170,
        nh=66,
    )
    d.node("raw", 0, 0, "raw/sources", "originals, read only", "data")
    d.node("ext", 1, 0, "Extraction", "MarkItDown, OCR, queue", "agent")
    d.node("vault", 2, 0, "Vault", "wiki + registry, canonical", "data")
    d.node("tools", 3, 0, "Tools", "graph, deadlines, CLI", "agent")
    d.node("der", 4, 0, "derived/", "SQLite, DuckDB, disposable", "data")
    d.node("ag", 2, 1, "Agent", "Claude Code or Codex\nrules: AGENTS.md", "agent")
    d.node("dra", 3, 1, "Drafts", "theses, Word, PDF", "data")
    d.node("hu", 4, 1, "Human", "approves, signs, confirms", "human")
    d.node("sk", 2, 2, "Skills", "drafting, self-review,\nportal helpers", "agent")
    d.node("pb", 1, 2, "Playbooks, templates", "process and documents", "data")
    d.node("por", 4, 2, "Portal or court", "", "ext")
    d.edge("raw", "ext")
    d.edge("ext", "vault")
    d.edge("vault", "tools")
    d.edge("tools", "der")
    d.edge(
        "raw",
        "ag",
        frm="b",
        to="l",
        via=[(d.nodes["raw"].x + 56, d.nodes["ag"].y + d.nh / 2)],
        fo=-29,
        label="read only",
        ldx=-4,
        ldy=-9,
    )
    d.edge("ag", "vault", "writes", frm="t", to="b")
    d.edge("ag", "dra")
    d.edge("dra", "hu")
    d.edge("der", "hu", "CLI, dashboard", frm="b", to="t")
    d.edge("sk", "ag", "procedures", frm="t", to="b")
    d.edge("pb", "sk")
    d.edge("hu", "por", "signed, OK to file", frm="b", to="t")
    ybot = d.nodes["sk"].y + d.nh + 34
    d.edge(
        "por",
        "raw",
        "receipts and answers are new originals",
        kind="eh",
        frm="b",
        to="b",
        via=[(d.nodes["por"].x + 85, ybot), (d.nodes["raw"].x + 114, ybot)],
        to_off=29,
        lpos=(d.nodes["raw"].x + 450, ybot - 7),
    )
    return d


def data_model():
    d = Diagram(
        "04-data-model",
        "Documents, files, relations, chains and controls",
        "One document has several file variants. Relations link documents. A chain groups the documents of one process. Control points track dates and have a journal of decisions.",
        cw=290,
        ch=112,
        nw=190,
        nh=70,
    )
    d.node(
        "ch", 0, 1, "CHAIN", "CHAIN-YYYY-NNNNNN\none process and its status", "agent"
    )
    d.node("doc", 1, 1, "DOC", "DOC-YYYY-NNNNNN\nthe legal text itself", "human", h=74)
    d.node(
        "fi", 2, 0, "FILE", "docx, pdf, scan, copy\nsignature_status lives here", "data"
    )
    d.node(
        "rel", 2, 1, "REL", "responds_to, challenges\nneeds textual evidence", "agent"
    )
    d.node("dl", 2, 2, "DL", "control point\nfiling_status", "agent")
    d.node("ac", 3, 2, "ACTION", "append-only journal\nof decisions", "data")
    d.edge("ch", "doc", "groups")
    d.edge("doc", "fi", "has variants", mx=d.nodes["doc"].x + d.nw + 16, lseg="last")
    d.edge("doc", "rel", "links", mx=d.nodes["doc"].x + d.nw + 16, lseg="last")
    d.edge("doc", "dl", "tracked by", mx=d.nodes["doc"].x + d.nw + 16, lseg="last")
    d.edge("dl", "ac", "history")
    return d


def vault_layers():
    d = Diagram(
        "05-vault-layers",
        "Layers of the vault",
        "Originals become extracted text, then snapshots, then indexes and registries. Tools build a disposable database from them.",
        cw=222,
        ch=96,
        nw=190,
        nh=62,
    )
    d.node("raw", 1, 0, "raw/sources/", "your originals, read only", "data")
    d.node("ex", 1, 1, "wiki/extracted-sources/", "text, hashes, completeness", "data")
    d.node("sn", 1, 2, "wiki/document-snapshots/", "one card per document", "data")
    d.node("fv", 0, 3, "file-variant-index", "which file is which document", "data")
    d.node(
        "rl",
        1,
        3,
        "document-relationship-index",
        "directed links with evidence",
        "data",
        w=214,
    )
    d.node(
        "cr",
        2,
        3,
        "procedural-chain-registry",
        "processes and next actions",
        "data",
        w=204,
    )
    d.node("dl", 3, 2, "deadlines.jsonl", "control points (registry/)", "data", w=200)
    d.node(
        "ca",
        3,
        3,
        "registry/control-actions.jsonl",
        "decision history, append-only",
        "data",
        w=216,
    )
    d.node("bd", 1, 4, "Tools: build", "graph, index, checks", "agent")
    d.node("dv", 1, 5, "derived/", "generated, never edited", "data")
    d.edge("raw", "ex", "agent reads, extracts")
    d.edge("ex", "sn")
    d.edge("sn", "fv")
    d.edge("sn", "rl")
    d.edge("sn", "cr", frm="b", to="t")
    d.edge("sn", "dl", "control points")
    d.edge("dl", "ca")
    d.edge("fv", "bd", frm="b", to="t")
    d.edge("rl", "bd")
    d.edge("cr", "bd", frm="b", to="t")
    d.edge(
        "ca", "bd", frm="b", to="r", via=[(d.nodes["ca"].x + 108, d.nodes["bd"].y + 31)]
    )
    d.edge("bd", "dv")
    return d


def stages():
    d = Diagram(
        "06-stages",
        "Fifteen stages from an incoming document to a monitored filing",
        "Intake, extraction, registration, relations and deadlines; then theses, drafting and review with owner gates; then signing and filing by the owner; then recording and monitoring.",
        cw=176,
        ch=170,
        nw=150,
        nh=66,
    )
    for i, (t, s) in enumerate(
        [
            ("1 Intake", "originals unchanged,\nSHA-256"),
            ("2 Extraction, OCR", "text with provenance"),
            ("3 Registration", "a card per document"),
            ("4 Relations", "directed, evidenced"),
            ("5 Deadlines", "controls, filings"),
        ]
    ):
        d.node(f"s{i + 1}", i, 0, t, s, "agent")
    d.node("s6", 0, 1, "6 Theses", "numbered, with norms", "agent")
    d.node("g1", 1, 1, "7 Gate 1", "owner approves theses", "human")
    d.node("s8", 2, 1, "8 Draft in Word", "from a template", "agent")
    d.node("s9", 3, 1, "9 Self-review", "fresh agent context", "agent")
    d.node("g2", 4, 1, "10 Gate 2", "exact Word version", "human")
    d.node("s11", 5, 1, "11 PDF", "from approved Word", "agent")
    d.node("g3", 0, 2, "12 Signing", "owner, in Gosklyuch", "human")
    d.node("g4", 1, 2, "13 Filing", "agent, after your OK", "agent")
    d.node("s14", 2, 2, "14 Recording", "receipt, control", "agent")
    d.node("s15", 3, 2, "15 Monitoring", "received to result", "agent")
    d.frame(["s1", "s2", "s3", "s4", "s5"], "Intake and analysis", pad=14)
    d.frame(["s6", "g1", "s8", "s9", "g2", "s11"], "Preparation", pad=14, bot=26)
    d.frame(["g3", "g4", "s14", "s15"], "Filing and control", pad=14)
    for a, b in (
        ("s1", "s2"),
        ("s2", "s3"),
        ("s3", "s4"),
        ("s4", "s5"),
        ("s6", "g1"),
        ("g1", "s8"),
        ("s8", "s9"),
        ("s9", "g2"),
        ("g2", "s11"),
        ("g3", "g4"),
        ("g4", "s14"),
        ("s14", "s15"),
    ):
        d.edge(a, b)
    d.edge("s5", "s6", frm="b", to="t", my=d.nodes["s5"].y + d.nh + 41)
    d.edge("s11", "g3", frm="b", to="t", my=d.nodes["s11"].y + d.nh + 54)
    d.loop("g1", "s6", "b", 22, "edits")
    d.loop("g2", "s8", "b", 22, "substantive edit")
    xl = d.nodes["s1"].x - 26
    yb = d.nodes["s15"].y + d.nh + 34
    d.edge(
        "s15",
        "s1",
        "the answer arrives as a new document",
        kind="eh",
        frm="b",
        to="l",
        via=[(d.nodes["s15"].x + 75, yb), (xl, yb), (xl, d.nodes["s1"].y + 33)],
        lpos=(d.nodes["s15"].x - 150, yb - 7),
    )
    return d


def status_ladder():
    d = Diagram(
        "07-status-ladder",
        "Eight separate events instead of one 'filed'",
        "Prepared, approved, signed, sent, received, registered, under review and result are eight events, each with its own evidence. Recording one never sets another.",
        cw=236,
        ch=150,
        nw=204,
        nh=70,
    )
    rows = [
        ("1 prepared", "draft in the vault", "agent"),
        ("2 approved", "named version + hash", "human"),
        ("3 signed", "PDF + .sig, both hashed", "human"),
        ("4 sent", "receipt, submission number", "agent"),
        ("5 received", "portal status with a date", "data"),
        ("6 registered", "number or notice in hand", "data"),
        ("7 under review", "status or notice", "data"),
        ("8 result", "decision stored as a document", "good"),
    ]
    for i, (t, s, k) in enumerate(rows):
        d.node(f"r{i + 1}", i % 4, i // 4, t, s, k)
    for i in range(1, 8):
        if i == 4:
            d.edge("r4", "r5", frm="b", to="t", my=d.nodes["r4"].y + d.nh + 29)
        else:
            d.edge(f"r{i}", f"r{i + 1}")
    d.frame(["r1", "r2", "r3", "r4"], "Done by the owner and the agent", pad=14)
    d.frame(
        ["r5", "r6", "r7", "r8"], "Done by the body, seen through the portal", pad=14
    )
    d.text(
        d.ox + 1.5 * d.cw + d.nw / 2,
        d.oy + 1 * d.ch + d.nh + 46,
        "Recording one rung never sets another. Unknown is not absent.",
        "s",
    )
    return d


def unknown_outcome():
    d = Diagram(
        "08-unknown-outcome",
        "What to do when the outcome of a send is unknown",
        "Stop, record unknown_outcome, check the portal history by hand, and only then decide whether a new attempt is justified.",
        cw=214,
        ch=104,
        nw=184,
        nh=66,
    )
    d.node(
        "a",
        0,
        0,
        "Outcome unknown",
        "timeout, CAPTCHA, expired\nsession, layout changed",
        "bad",
    )
    d.node("b", 1, 0, "1 Stop", "do not press submit again", "plain")
    d.node(
        "c", 2, 0, "2 Record", "sent = unknown_outcome\nfiling_status: unknown", "agent"
    )
    d.node(
        "e",
        3,
        0,
        "3 Check by hand",
        "portal history, list of\nsubmissions, by subject",
        "human",
    )
    d.node("q", 3, 1, "Found it?", "", "plain", h=52)
    d.node("f", 2, 1, "sent = confirmed", "with the evidence", "good")
    d.node("g", 3, 2, "Record: not found", "and the date you checked", "agent")
    d.node("h", 2, 2, "New attempt justified?", "", "plain", h=52)
    d.node("i", 1, 2, "Repeat, note why", "", "agent")
    d.node("j", 2, 3, "Do not repeat", "a duplicate can cost more\nthan a delay", "bad")
    d.edge("a", "b")
    d.edge("b", "c")
    d.edge("c", "e")
    d.edge("e", "q", frm="b", to="t")
    d.edge("q", "f", "yes")
    d.edge("q", "g", "verifiably not", frm="b", to="t")
    d.edge("g", "h")
    d.edge("h", "i", "yes")
    d.edge("h", "j", "no", frm="b", to="t")
    return d


def gates():
    d = Diagram(
        "09-gates",
        "Three approval gates",
        "Theses, the exact Word version and the PDF each need the owner's approval. Edits send the work back one step. The owner signs; the agent files only after the owner's confirmation.",
        cw=138,
        ch=118,
        nw=118,
        nh=64,
    )
    d.node("th", 0, 0, "Theses", "norm + document\nper claim", "agent")
    d.node("g1", 1, 0, "Gate 1", "approve, edit\nor reject", "human")
    d.node("wd", 2, 0, "Word draft", "from a template", "agent")
    d.node("sr", 3, 0, "Self-review", "fresh context", "agent")
    d.node("g2", 4, 0, "Gate 2", "exact version\nname + SHA-256", "human")
    d.node("pd", 5, 0, "PDF", "from approved\nWord", "agent")
    d.node("g3", 6, 0, "Gate 3", "owner signs and\nconfirms filing", "human")
    for a, b in (
        ("th", "g1"),
        ("g1", "wd"),
        ("wd", "sr"),
        ("sr", "g2"),
        ("g2", "pd"),
        ("pd", "g3"),
    ):
        d.edge(a, b)
    d.loop("g1", "th", "t", 34, "edits")
    d.loop("g2", "wd", "t", 34, "substantive edit")
    d.note("g1", "allows only a Word draft", 24)
    d.note("g2", "no PDF before this", 24)
    d.note("g3", "agent files only after OK", 24)
    return d


ALL = [
    journey,
    pipeline,
    architecture,
    data_model,
    vault_layers,
    stages,
    status_ladder,
    unknown_outcome,
    gates,
]
