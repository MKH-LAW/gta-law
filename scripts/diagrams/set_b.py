"""Figures 10-25: skills, tools, extraction, channels, monitoring, privacy."""

from dg import Diagram


def skills_chain():
    d = Diagram(
        "10-skills-chain",
        "How the five skills chain in the process",
        "Collection feeds the vault. Self-review and drafting prepare the document. Remote access and bailiff submissions are the two filing helpers. The owner signs and confirms; the agent files.",
        cw=236,
        ch=100,
        nw=210,
        nh=64,
    )
    d.node("src", 0, 0, "Gosuslugi, mail,\ncourt cabinet", "", "ext")
    d.node(
        "gc", 1, 0, "gosuslugi-collection", "read-only: originals,\nhashes, checkpoint"
    )
    d.node(
        "ing",
        2,
        0,
        "Vault ingest",
        "extraction, cards, deadlines\n(the vault's own tools)",
    )
    d.node(
        "sr1",
        3,
        0,
        "russian-legal-self-review",
        "stage 1: chronology,\nduty, norm, position",
    )
    d.node("th", 3, 1, "Theses for approval", "gate 1", "human")
    d.node("dr", 2, 1, "russian-legal-drafting", "theses, Word, PDF,\nchannel limits")
    d.node(
        "sr2",
        1,
        1,
        "russian-legal-self-review",
        "stages 2 and 3: proofreading,\nthe pre-filing check",
    )
    d.node(
        "ra",
        0,
        1,
        "russian-court-remote-access",
        "motion for electronic\nreview of the case file",
    )
    d.node(
        "fs",
        1,
        2,
        "gosuslugi-fssp-submissions",
        "complaint to bailiffs\nvia the portal form",
    )
    d.node("us", 0, 2, "You sign and confirm", "", "human")
    d.node("rec", 0, 3, "Receipt, status, control", "a new incoming document", "data")
    for a, b in (
        ("src", "gc"),
        ("gc", "ing"),
        ("ing", "sr1"),
        ("sr1", "th"),
        ("th", "dr"),
        ("dr", "sr2"),
        ("sr2", "ra"),
        ("ra", "us"),
        ("fs", "us"),
        ("us", "rec"),
    ):
        d.edge(a, b)
    d.edge("sr2", "fs", frm="b", to="t")
    xl = d.nodes["rec"].x - 24
    yt = d.nodes["src"].y - 26
    d.edge(
        "rec",
        "ing",
        "feeds the next round",
        kind="eh",
        frm="l",
        to="t",
        via=[
            (xl, d.nodes["rec"].y + d.nh / 2),
            (xl, yt),
            (d.nodes["ing"].x + d.nw / 2, yt),
        ],
        lpos=(d.nodes["ing"].x - 60, yt - 7),
    )
    return d


def drafting():
    d = Diagram(
        "11-drafting",
        "russian-legal-drafting: from instruction to hand-off",
        "Goal, theses, owner approval, Word draft, owner approval of the exact version, PDF from the approved Word, hand-off. Self-review runs before theses and before hand-off.",
        cw=196,
        ch=118,
        nw=160,
        nh=64,
    )
    d.node(
        "pf", 1, 0, "Profile", "applicant, format_order,\nsignature_mode, ...", "data"
    )
    d.node("in", 0, 1, "Inputs", "instruction, vault\nevidence, template", "data")
    d.node("s1", 1, 1, "1 Goal", "one paragraph: result,\nact, who may act")
    d.node("r1", 2, 1, "Self-review", "before theses")
    d.node("s2", 3, 1, "2 Theses", "norm + document each;\nweak ones removed")
    d.node("a1", 4, 1, "Approval 1", "the theses", "human")
    d.node("s3", 4, 2, "3 Word draft", "check_docx_format.py,\ncheck_portal_text.py")
    d.node("a2", 3, 2, "Approval 2", "the exact final\nversion", "human")
    d.node("s4", 2, 2, "4 PDF", "only from approved Word", "agent")
    d.node("r2", 1, 2, "Self-review", "before hand-off")
    d.node("s5", 0, 2, "5 Hand-off", "you sign and confirm;\nagent files per playbook", "good")
    for a, b in (
        ("in", "s1"),
        ("s1", "r1"),
        ("r1", "s2"),
        ("s2", "a1"),
        ("a1", "s3"),
        ("s3", "a2"),
        ("a2", "s4"),
        ("s4", "r2"),
        ("r2", "s5"),
    ):
        d.edge(a, b)
    d.edge("pf", "s1", kind="ed", frm="b", to="t")
    d.loop("a1", "s2", "t", 30, "edits")
    d.loop("a2", "s3", "b", 28, "edits")
    return d


def self_review():
    d = Diagram(
        "12-self-review",
        "russian-legal-self-review: three review points",
        "Before presenting theses, when proofreading a draft, and immediately before filing. Each point ends in a short written report to the owner.",
        cw=300,
        ch=82,
        nw=262,
        nh=54,
    )
    cols = [
        (
            "Point 1: before theses",
            [
                ("Goal and stage", "what is wanted now, who may act"),
                ("Primary sources", "registry, appeals already filed"),
                ("Separate the kinds", "assertion, fact, statement, unknown"),
                ("Chronology per subject", "demand, filing, forwarding, court"),
                ("Norms", "checked at the event date and now"),
                ("Periods", "working days, art. 15 of Law 229-FZ"),
                ("Theses", "fact, norm, violation, request"),
            ],
        ),
        (
            "Point 2: proofreading a draft",
            [
                ("Compare", "approved theses, primary documents"),
                ("Particulars", "addressee, date, number, quotes"),
                ("Excluded particulars", "header, footers, template"),
                ("Names of documents", "no technical IDs in the text"),
                ("Requests", "each follows from a concrete ground"),
            ],
        ),
        (
            "Point 3: just before filing",
            [
                ("Whole text", "addressee, competence, norms today"),
                ("Periods", "internal dates are not statutory"),
                ("Attachments", "legible, signature kind, channel"),
                ("Service remarks", "no times of day, no AI remarks"),
                ("Approval order", "approving theses is not an order to file"),
            ],
        ),
    ]
    for c, (cap, steps) in enumerate(cols):
        ids = []
        for r, (t, s) in enumerate(steps):
            nid = f"p{c}{r}"
            d.node(nid, c, r, t, s, "agent")
            ids.append(nid)
            if r:
                d.edge(f"p{c}{r - 1}", nid)
        d.frame(ids, cap, pad=14)
    d.node(
        "rep", 2, 5, "Short report to you", "confirmed, checked, still unknown", "data"
    )
    d.edge("p24", "rep")
    d.edge("p00", "p10", frm="r", to="l", kind="ed")
    d.edge("p10", "p20", frm="r", to="l", kind="ed")
    return d


def remote_access():
    d = Diagram(
        "13-remote-access",
        "russian-court-remote-access: a motion for electronic review",
        "Check the facts and norms, never assume acceptance from a number, draft a short conditional motion, approve, sign, file and track the stages separately.",
        cw=300,
        ch=94,
        nw=220,
        nh=62,
    )
    d.node(
        "in",
        0,
        0,
        "Inputs",
        "court, case number, profile,\nstage, motions already filed",
        "data",
    )
    d.node("chk", 0, 1, "Check vault and sources", "no archive or original changed")
    d.node("q", 0, 2, "Accepted for proceedings?", "", "plain", h=56)
    d.node(
        "d",
        1,
        2,
        "Do not claim participant\nstatus from a number",
        "registration or forwarding\nis not acceptance",
        "bad",
        h=70,
    )
    d.node(
        "e", 0, 3, "Verify norms on the date", "KAS art. 45, GPK art. 35,\nAPK art. 41"
    )
    d.node(
        "f",
        0,
        4,
        "Part 4.1 is conditional",
        "access MAY be given; refusal\nor partial access is realistic",
    )
    d.node(
        "g",
        2,
        4,
        "Short motion",
        "court, number, applicant, norms,\none confirmed sentence, request",
    )
    d.node(
        "h", 2, 3, "Minimal profile", "no residence abroad, no history,\nno attachments"
    )
    d.node(
        "i", 2, 2, "Approval path", "theses, Word, PDF, each\nafter explicit approval"
    )
    d.node("j", 2, 1, "You sign and confirm", "", "human")
    d.node(
        "k",
        2,
        0,
        "Track separately",
        "sent, number, signature check,\nregistered, decision, access",
        "good",
    )
    d.edge("in", "chk")
    d.edge("chk", "q")
    d.edge("q", "e", "yes: established")
    d.edge("q", "d", "no")
    d.edge("d", "e", frm="b", to="r")
    d.edge("e", "f")
    d.edge("f", "g")
    for a, b in (("g", "h"), ("h", "i"), ("i", "j"), ("j", "k")):
        d.edge(a, b)
    return d


def collection():
    d = Diagram(
        "14-collection",
        "gosuslugi-collection: read-only collection with a checkpoint",
        "One application at a time, verify that a real file appeared, record its hash, save per application ID, update the checkpoint, and continue from the first unverified item.",
        cw=236,
        ch=104,
        nw=200,
        nh=64,
    )
    d.node(
        "in", 0, 0, "Inputs", "date range, types, folder,\nyour logged-in tab", "data"
    )
    d.node("b", 1, 0, "1 Use the open tab", "confirm URL, page, range")
    d.node(
        "c",
        2,
        0,
        "2 One application",
        "ID, date, number, status,\nauthority; open documents",
    )
    d.node(
        "dd", 3, 0, "3 Download all", "inside the application,\nelse each attachment"
    )
    d.node("e", 3, 1, "New non-empty file?", "", "plain", h=56)
    d.node("i", 2, 1, "4 Record name, SHA-256", "ZIP: keep it, then extract")
    d.node(
        "j",
        1,
        1,
        "5 Save per application",
        "never overwrite; duplicates\nlinked by hash",
    )
    d.node("k", 0, 1, "6 Update PROGRESS.md", "checkpoint, and check it\nwas written")
    d.node("f", 3, 2, "Retry once", "via the attachment's\nown action")
    d.node("g", 2, 2, "Worked?", "", "plain", h=56)
    d.node(
        "h",
        2,
        3,
        "Record as pending",
        "exact failure; go on only\nwith an independent item",
        "bad",
    )
    d.node("l", 0, 2, "More applications?", "", "plain", h=56)
    d.node(
        "m",
        1,
        2,
        "Report in three states",
        "feed inspected / packages\nverified / processed",
        "good",
    )
    for a, b in (("in", "b"), ("b", "c"), ("c", "dd")):
        d.edge(a, b)
    d.edge("dd", "e", frm="b", to="t")
    d.edge("e", "i", "yes")
    d.edge("i", "j")
    d.edge("j", "k")
    d.edge("k", "l", frm="b", to="t")
    d.edge("e", "f", "no", frm="b", to="t")
    d.edge("f", "g")
    d.edge("g", "i", "yes", frm="t", to="b")
    d.edge("g", "h", "no", frm="b", to="t")
    d.edge("l", "m", "no")
    xl = d.nodes["l"].x - 24
    yt = d.nodes["in"].y - 26
    d.edge(
        "l",
        "c",
        "yes: from the first unverified one",
        kind="eh",
        frm="l",
        to="t",
        via=[
            (xl, d.nodes["l"].y + d.nodes["l"].h / 2),
            (xl, yt),
            (d.nodes["c"].x + d.nw / 2, yt),
        ],
        lpos=(d.nodes["c"].x - 40, yt - 7),
    )
    return d


def fssp():
    d = Diagram(
        "15-fssp",
        "gosuslugi-fssp-submissions: a complaint to bailiffs",
        "Prepare and review, then stop at the final screen. Submit only on an explicit instruction naming the document and the addressee, and never repeat when the outcome is unclear.",
        cw=208,
        ch=104,
        nw=170,
        nh=62,
    )
    d.node(
        "in", 0, 0, "Instruction + evidence", "vault, your session,\nprofile", "data"
    )
    d.node("st", 1, 0, "Study materials", "answers, filings of\nthe last 10 days")
    d.node(
        "wh",
        2,
        0,
        "Whom to complain about",
        "art. 123, Law 229-FZ:\nofficial + higher addressee",
    )
    d.node("du", 3, 0, "Duplicate?", "", "plain", h=52)
    d.node("pr", 4, 0, "Prepare the text", "parallel court case\ndoes not bar it")
    d.node("d1", 3, 1, "Do not file again", "keep under control", "bad")
    d.node("sr", 4, 1, "Self-review", "norms, edition,\napplicability")
    d.node("ck", 4, 2, "Field limit and symbols", "check_portal_text.py")
    d.node(
        "fm", 3, 2, "Fill the form", "capacity, proceeding,\nofficial; read warnings"
    )
    d.node("rp", 2, 2, "Pre-submission report", "stop at the final screen")
    d.node(
        "jj",
        1,
        2,
        "Explicit instruction?",
        "names document\nand addressee",
        "human",
        h=70,
    )
    d.node("kk", 1, 1, "Wait", "do not submit", "bad")
    d.node("ll", 0, 2, "Interval kept?", "if you set one", "plain", h=56)
    d.node("mm", 0, 1, "Wait", "until it is certain", "bad")
    d.node("nn", 0, 3, "Press submit", "", "agent")
    d.node("oo", 1, 3, "Outcome clear?", "", "plain", h=52)
    d.node(
        "qq",
        2,
        3,
        "Save receipt, number, date",
        "server-side text, hashes,\ncontrol record",
        "good",
    )
    d.node("pp", 1, 4, "Do not repeat", "check history and\nreceipt first", "bad")
    for a, b in (("in", "st"), ("st", "wh"), ("wh", "du")):
        d.edge(a, b)
    d.edge("du", "pr", "else")
    d.edge("du", "d1", "yes", frm="b", to="t")
    d.edge("pr", "sr", frm="b", to="t")
    d.edge("sr", "ck", frm="b", to="t")
    for a, b in (("ck", "fm"), ("fm", "rp"), ("rp", "jj")):
        d.edge(a, b)
    d.edge("jj", "kk", "no", frm="t", to="b")
    d.edge("jj", "ll", "yes")
    d.edge("ll", "mm", "no", frm="t", to="b")
    d.edge("ll", "nn", "yes", frm="b", to="t")
    d.edge("nn", "oo")
    d.edge("oo", "qq", "yes")
    d.edge("oo", "pp", "no", frm="b", to="t")
    return d


def fssp_ladder():
    d = Diagram(
        "16-fssp-ladder",
        "Whom to complain to in the bailiff service",
        "A complaint goes to the superior of the official whose act is contested. If the senior bailiff approved the decision, or the act is the senior bailiff's own, it goes one level higher.",
        cw=250,
        ch=100,
        nw=190,
        nh=62,
    )
    d.node("a", 0, 0, "Bailiff in charge", "of the proceeding", "plain")
    d.node("b", 1, 0, "Senior bailiff", "", "plain")
    d.node("c", 2, 0, "Chief bailiff", "of the region", "plain")
    d.node("e", 3, 0, "Chief bailiff", "of the Russian Federation", "plain")
    d.node(
        "x",
        1,
        1,
        "Senior bailiff approved it,\nor it is their own act",
        "skip a level",
        "human",
        w=214,
        h=70,
    )
    for a, b in (("a", "b"), ("b", "c"), ("c", "e")):
        d.edge(a, b)
    d.edge("x", "c", kind="ed", frm="r", to="b")
    return d


def tools():
    d = Diagram(
        "17-tools",
        "Tools: from the canon to derived databases and interfaces",
        "Two builders read the canonical Markdown and JSONL. They write disposable databases. The CLI, dashboard and SQL runner read them. Dashboard decisions go back to the journal.",
        cw=244,
        ch=104,
        nw=196,
        nh=64,
    )
    d.node("k1", 0, 0, "document-snapshots/", "DOC-*.md, one per document", "data")
    d.node(
        "k2",
        0,
        1,
        "wiki indexes",
        "relationships, chains,\nfile lookup and variants",
        "data",
    )
    d.node(
        "k3",
        0,
        2,
        "registry/",
        "deadlines.jsonl, control-\nactions.jsonl, policy",
        "data",
    )
    d.node("t1", 1, 0, "build_local_court_index.py", "full-text index", "agent", w=210)
    d.node(
        "t2",
        1,
        1,
        "build_court_graph_registry.py",
        "typed procedural graph",
        "agent",
        w=210,
    )
    d.node(
        "t3",
        1,
        3,
        "court_deadline_rules.py\ncourt_control_actions.py",
        "libraries used by the build",
        "agent",
        w=210,
        h=76,
    )
    d.node("i1", 2, 0, "derived/local-data/", "SQLite FTS5, DuckDB, Parquet", "data")
    d.node("i2", 2, 1, "derived/court-graph/", "SQLite, DuckDB, Parquet", "data")
    d.node("u1", 3, 0, "obsidian_court_cli.py", "terminal navigation", "good")
    d.node("u3", 3, 1, "run_duckdb_sql.py", "read-only SQL", "good")
    d.node("u2", 3, 2, "run_court_dashboard.py", "browser, loopback only", "good")
    d.edge("k1", "t1")
    d.edge(
        "k1", "t2", frm="r", to="l", fo=14, to_off=-20, mx=d.nodes["k1"].x + d.nw + 20
    )
    d.edge("k2", "t2")
    d.edge("k3", "t2", frm="r", to="l", fo=0, to_off=20, mx=d.nodes["k3"].x + d.nw + 20)
    d.edge("t1", "i1")
    d.edge("t2", "i2")
    d.edge("t3", "t2", "library", kind="ed", frm="t", to="b")
    for u in ("u1", "u3"):
        d.edge("i2", u, mx=d.nodes["i2"].x + d.nw + 22)
    d.edge("i2", "u2", mx=d.nodes["i2"].x + d.nw + 22)
    yb = d.nodes["t3"].y + 76 + 24
    d.edge(
        "u2",
        "k3",
        "appends decisions",
        kind="eh",
        frm="b",
        to="b",
        via=[(d.nodes["u2"].x + d.nw / 2, yb), (d.nodes["k3"].x + d.nw / 2, yb)],
        lpos=(d.nodes["k3"].x + 420, yb - 7),
    )
    return d


def deadlines():
    d = Diagram(
        "18-deadlines",
        "court_deadline_rules.py: classify, assess, compile, runtime",
        "Each outgoing document is classified, assessed as statutory, internal or undetermined, compiled into a control point, and given a state for today.",
        cw=170,
        ch=122,
        nw=150,
        nh=64,
    )
    d.node("d", 0, 0, "Outgoing\ndocument", "", "data")
    d.node("cl", 1, 0, "classify", "one rule per document;\nstructured fields first")
    d.node("sp", 2, 0, "Special procedure?", "criminal, disciplinary", "plain")
    d.node("as", 3, 0, "assess", "control date, formula,\nbasis, evidence, doubts")
    d.node(
        "q",
        4,
        0,
        "Checks passed?",
        "rule reviewed,\nexceptions checked,\ntrigger documented",
        "plain",
        h=78,
    )
    d.node("man", 2, 1, "Manual review", "generic appeal term\nis not applied", "bad")
    d.node("st", 3, 1, "Statutory deadline", "", "good")
    d.node("in", 4, 1, "Internal control", "14 calendar days\nby default", "agent")
    d.node("un", 5, 1, "Undetermined", "no data", "data")
    d.node(
        "cc",
        4,
        2,
        "compile_controls",
        "DL-AUTO-DOC-... each;\nanswer date is not\nthe filing date",
        h=78,
    )
    d.node("rt", 4, 3, "runtime", "today's state")
    d.node(
        "sts",
        4,
        4,
        "due_today, due_soon, control_overdue, waiting, resolved,\nsuperseded, suspended, response_review, needs_review",
        "",
        "data",
        w=470,
        h=50,
    )
    d.edge("d", "cl")
    d.edge("cl", "sp")
    d.edge("sp", "as", "no")
    d.edge("as", "q")
    d.edge("sp", "man", "yes", frm="b", to="t")
    d.edge("q", "st", "yes", frm="b", to="t", lseg="last")
    d.edge("q", "in", "no", frm="b", to="t", fo=0, lseg="last")
    d.edge("q", "un", "no data", frm="b", to="t", lseg="last")
    for u in ("st", "in", "un"):
        d.edge(u, "cc", frm="b", to="t")
    d.edge("cc", "rt")
    d.edge("rt", "sts", frm="b", to="t")
    return d


def control_journal():
    d = Diagram(
        "19-control-journal",
        "court_control_actions.py: the state of a control point",
        "Each event in the append-only journal moves a control point between states. Confirming a response or completing a control needs a supporting document.",
        cw=260,
        ch=124,
        nw=176,
        nh=62,
    )
    d.node("n", 0, 0, "New control point", "deadlines.jsonl", "data")
    d.node("aw", 1, 0, "awaiting_response", "", "agent")
    d.node(
        "ca",
        2,
        0,
        "candidate_response_review",
        "a possible answer was linked",
        "human",
        w=214,
    )
    d.node("nd", 2, 1, "needs_decision", "", "human")
    d.node("co", 3, 1, "completed", "", "good")
    d.edge("n", "aw", "created")
    d.edge("aw", "ca", "candidate_linked")
    d.loop("ca", "aw", "t", 32, "candidate_rejected")
    d.edge("ca", "nd", "response_confirmed", frm="b", to="t", lseg="first")
    d.edge("aw", "nd", "response_confirmed", frm="b", to="l")
    d.edge("nd", "co", "completed", frm="r", to="l", fo=-10, to_off=-10)
    d.edge("co", "nd", "reopened", kind="eh", frm="l", to="r", fo=10, to_off=10)
    d.text(
        d.nodes["aw"].x + 230,
        d.nodes["nd"].y + d.nh + 46,
        "response_confirmed and completed need a supporting_document_id.",
        "s",
    )
    d.text(
        d.nodes["aw"].x + 230,
        d.nodes["nd"].y + d.nh + 62,
        "A control is never closed without a document that proves it.",
        "s",
    )
    return d


def dashboard_append():
    d = Diagram(
        "20-dashboard-append",
        "How the dashboard records a decision safely",
        "The new journal is written to a pending file, the database is rebuilt from it, and both are replaced only if the rebuild succeeds. A failure leaves the journal untouched.",
        cw=196,
        ch=110,
        nw=166,
        nh=64,
    )
    d.node("h", 0, 0, "You confirm a decision", "with a supporting\ndocument", "human")
    d.node(
        "w",
        1,
        0,
        "Pending journal",
        "write_staged_append:\nnew file, old one untouched",
        "agent",
    )
    d.node("rb", 2, 0, "Rebuild the database", "from the pending journal", "agent")
    d.node("q", 3, 0, "Rebuild succeeded?", "", "plain", h=56)
    d.node("ok", 3, 1, "Replace both", "journal and database,\nthen: recorded", "good")
    d.node("bad", 4, 0, "Error shown", "canonical journal\nuntouched", "bad")
    d.edge("h", "w")
    d.edge("w", "rb")
    d.edge("rb", "q")
    d.edge("q", "ok", "yes", frm="b", to="t")
    d.edge("q", "bad", "no")
    return d


def extraction():
    d = Diagram(
        "21-extraction",
        "Text extraction and OCR",
        "Originals are inventoried and converted, then routed by status: readable text to the queue, scans to OCR with a quality gate, everything else held for a person.",
        cw=228,
        ch=108,
        nw=168,
        nh=64,
    )
    d.node("o", 0, 0, "Originals", "GTH_SOURCES_ROOT,\nread only", "data")
    d.node("inv", 1, 0, "Inventory", "hash, size limit, changed-\nwhile-reading check")
    d.node("cv", 2, 0, "Convert", "MarkItDown, pdftotext,\nLibreOffice, readers")
    d.node("st", 3, 0, "Status?", "each attempt recorded", "plain", h=64)
    d.node("w", 4, 0, "extracted-sources/", "text + provenance JSON,\nreview:required", "data")
    d.node("hold", 2, 1, "Held for a person", "partial, empty, unsupported,\nfailed: never queued", "bad")
    d.node("ocr", 3, 1, "OCR queue", "Tesseract rus+eng, 300 dpi,\npage by page, cached")
    d.node("g", 3, 2, "OCR gate", ">=100 chars, >=20 per\npage, confidence >= 50", "plain", h=64)
    d.node("nr", 2, 2, "needs_review", "weak pages:\nnothing is invented", "bad")
    d.node("qr", 4, 2, "Queue record", "ocr_unreviewed,\nreview:required", "data")
    d.node("qq", 4, 3, "Queue", "segments, strict dedupe,\ncuration holds", "agent")
    d.node("ss", 3, 3, "source_search", "exact quotes with\nline numbers", "good")
    d.node("hs", 4, 4, "Hindsight", "optional, off by default", "ext")
    for a, b in (("o", "inv"), ("inv", "cv"), ("cv", "st")):
        d.edge(a, b)
    d.edge("st", "w", "ok")
    d.edge("st", "hold", "other", frm="b", to="t", fo=-24)
    d.edge("st", "ocr", "needs_ocr", frm="b", to="t", fo=0)
    d.edge("ocr", "g", frm="b", to="t")
    d.edge("g", "nr", "weak")
    d.edge("g", "qr", "passed")
    xr = d.nodes["w"].x + d.nw + 22
    d.edge(
        "w",
        "qq",
        frm="r",
        to="r",
        via=[
            (xr, d.nodes["w"].y + d.nh / 2),
            (xr, d.nodes["qq"].y + d.nh / 2),
        ],
    )
    d.edge("qr", "qq", frm="b", to="t")
    d.edge("qq", "ss")
    d.edge("qq", "hs", "--allow-network", kind="ed", frm="b", to="t")
    return d


def channels():
    d = Diagram(
        "22-channels",
        "Channels and playbooks: from the approved PDF to the filing",
        "The owner signs, a channel playbook applies, a pre-send review runs, the agent files after the owner's confirmation, and the receipt is recorded with an internal control point.",
        cw=212,
        ch=84,
        nw=184,
        nh=62,
    )
    d.node("pdf", 0, 1, "Approved PDF", "", "data", dy=42)
    d.node(
        "sg",
        1,
        1,
        "You sign in Gosklyuch",
        "agent then checks hashes,\nPDF + .sig pairing",
        "human",
        dy=42,
        h=70,
    )
    d.node("c1", 2, 0, "FSSP via Gosuslugi", "fssp-gosuslugi", "agent")
    d.node("c2", 2, 1, "Prosecutor via Gosuslugi", "prosecutor-gosuslugi", "agent")
    d.node("c3", 2, 2, "Sud.RF / GAS Pravosudie", "sudrf-gas-pravosudie", "agent")
    d.node(
        "c4",
        2,
        3,
        "Access to case materials",
        "remote-access-to-\ncase-materials",
        "agent",
    )
    d.node(
        "pre",
        3,
        1,
        "Pre-send review",
        "addressee, subject,\nattachments, legibility,\nearlier filings",
        "agent",
        dy=42,
        h=78,
    )
    d.node("sn", 4, 1, "Agent files", "after your explicit OK", "agent", dy=42)
    d.node(
        "rc",
        4,
        2,
        "Receipt and its hash",
        "per-filing record,\ninternal control point",
        "data",
        dy=42,
    )
    d.edge("pdf", "sg")
    for c in ("c1", "c2", "c3", "c4"):
        d.edge("sg", c, mx=d.nodes["sg"].x + d.nw + 14)
        d.edge(c, "pre", mx=d.nodes["pre"].x - 14)
    d.edge("pre", "sn")
    d.edge("sn", "rc", frm="b", to="t")
    return d


def monitoring():
    d = Diagram(
        "23-monitoring",
        "Monitoring: what to watch, in order",
        "Received, registered, under consideration, result. Each rung is recorded with its own evidence, and a result starts a new round.",
        cw=236,
        ch=118,
        nw=204,
        nh=68,
    )
    d.node("s", 0, 0, "Filing sent", "", "human")
    d.node(
        "r1", 1, 0, "1 Received", "portal status text and\nthe date you saw it", "data"
    )
    d.node(
        "r2",
        2,
        0,
        "2 Registered",
        "number or notice, often later\nor elsewhere: keep both",
        "data",
    )
    d.node(
        "r3",
        3,
        0,
        "3 Under consideration",
        "a court accepted a claim only\nby its own act or case card",
        "data",
    )
    d.node(
        "r4",
        3,
        1,
        "4 Result",
        "save, hash, register, link\nwith the quoted basis",
        "good",
    )
    d.node(
        "as",
        2,
        1,
        "Assess the result",
        "demand met? executed?\nnew ground to appeal?",
        "agent",
    )
    d.node("nw", 1, 1, "New incoming document", "back to stage 1", "data")
    for a, b in (("s", "r1"), ("r1", "r2"), ("r2", "r3")):
        d.edge(a, b)
    d.edge("r3", "r4", frm="b", to="t")
    d.edge("r4", "as")
    d.edge("as", "nw")
    return d


def duplicate_check():
    d = Diagram(
        "24-duplicate-check",
        "Duplicate check before a repeat filing",
        "Review the last ten days. A shared number alone is not a duplicate. The same demand with nothing new is not sent. A repeat needs a ground you can state and check.",
        cw=214,
        ch=130,
        nw=176,
        nh=64,
    )
    d.node(
        "rv",
        0,
        1,
        "Review the last 10 days",
        "date, number, addressee,\nthe act contested",
        "agent",
    )
    d.node("q1", 1, 1, "Only the number matches?", "", "plain", h=56)
    d.node("nd", 1, 0, "Not a duplicate", "compare substance and\naddressee", "good")
    d.node("q2", 2, 1, "Same demand, nothing new?", "", "plain", h=56, w=192)
    d.node("sp", 2, 2, "Do not send", "keep it under control", "bad")
    d.node("q3", 3, 1, "A ground you can state?", "", "plain", h=56)
    d.node("no", 3, 2, "Not a ground", "a day or two without\nan answer", "bad")
    d.node(
        "ok",
        4,
        1,
        "A repeat is justified",
        "say what differs from\nthe earlier filing",
        "good",
    )
    d.node(
        "gr",
        4,
        0,
        "Valid grounds",
        "term expired after competent\nreceipt or registration\nnew act or material fact\nanswer misses the point\nindependent procedural term",
        "data",
        h=104,
        dy=-24,
    )
    d.edge("rv", "q1")
    d.edge("q1", "nd", "yes", frm="t", to="b")
    d.edge("q1", "q2", "no")
    d.edge("q2", "sp", "yes", frm="b", to="t")
    d.edge("q2", "q3", "no")
    d.edge("q3", "ok", "yes")
    d.edge("q3", "no", "no", frm="b", to="t")
    d.edge("gr", "ok", kind="ed", frm="b", to="t")
    return d


def privacy():
    d = Diagram(
        "25-privacy",
        "What data leaves your computer",
        "The toolkit is local by default. Optional services need an explicit flag. The model provider sees whatever the agent reads.",
        cw=216,
        ch=150,
        nw=176,
        nh=64,
    )
    d.node("v", 0, 0, "Vault and originals", "", "data")
    d.node("t", 1, 0, "tools/", "builders, CLI, SQL", "agent")
    d.node("db", 2, 0, "Dashboard", "127.0.0.1, no login", "agent")
    d.node("e", 3, 0, "extraction/", "convert, OCR, queue", "agent")
    d.node("ag", 0, 1, "Agent", "Claude Code, Codex, ...", "agent")
    d.node("pv", 1, 1, "Model provider", "sees the files\nthe agent reads", "ext")
    d.node("hs", 2, 1, "Hindsight", "retrieval server; a remote\nserver means data leaves", "ext")
    d.node("ts", 3, 1, "TypeSafe", "extract text goes to a\ncloud API, flag + key", "ext")
    d.node("gf", 4, 1, "Graphify", "prose and images go to\nyour assistant's provider", "ext")
    d.frame(["v", "t", "db", "e"], "Your computer: no network by default", pad=10)
    d.frame(["ag", "pv"], "The agent: outside the toolkit", pad=10)
    d.frame(["hs", "ts", "gf"], "Optional: off without an explicit flag", pad=10)
    d.edge("v", "t")
    d.edge("t", "db")
    yb = d.nodes["v"].y + d.nh + 18
    d.edge(
        "v",
        "e",
        frm="b",
        to="b",
        fo=50,
        to_off=0,
        via=[
            (d.nodes["v"].x + d.nw / 2 + 50, yb),
            (d.nodes["e"].x + d.nw / 2, yb),
        ],
    )
    d.edge("v", "ag", "the agent reads files", kind="ed", frm="b", to="t", fo=-50, to_off=-50, lseg="last")
    d.edge("ag", "pv")
    d.edge("e", "ts", "only with a flag", kind="ed", frm="b", to="t", lseg="last")
    d.edge("e", "hs", kind="ed", frm="b", to="t")
    return d


ALL = [
    skills_chain,
    drafting,
    self_review,
    remote_access,
    collection,
    fssp,
    fssp_ladder,
    tools,
    deadlines,
    control_journal,
    dashboard_append,
    extraction,
    channels,
    monitoring,
    duplicate_check,
    privacy,
]
