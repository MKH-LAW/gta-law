"""Tiny SVG diagram toolkit for the README figures.

Nodes sit on a grid, edges are orthogonal with rounded corners, every figure
is a self-contained SVG card that follows the viewer's light or dark scheme.
"""

from __future__ import annotations

from html import escape

FONT = '-apple-system, "Segoe UI", Helvetica, Arial, sans-serif'

CSS = f"""
.card {{ fill:#ffffff; stroke:#d0d7de; }}
.t {{ font:600 13px {FONT}; fill:#1f2328; }}
.s {{ font:400 11px {FONT}; fill:#59636e; }}
.cap {{ font:700 10px {FONT}; letter-spacing:.09em; fill:#59636e; }}
.lbl {{ font:500 11px {FONT}; fill:#3d444d; stroke:#ffffff; stroke-width:4; paint-order:stroke; stroke-linejoin:round; }}
.lblh {{ font:500 11px {FONT}; fill:#9a6700; stroke:#ffffff; stroke-width:4; paint-order:stroke; stroke-linejoin:round; }}
.e {{ fill:none; stroke:#6e7781; stroke-width:1.6; }}
.eh {{ fill:none; stroke:#bf8700; stroke-width:1.6; stroke-dasharray:5 4; }}
.ed {{ fill:none; stroke:#8c959f; stroke-width:1.4; stroke-dasharray:2 3; }}
.ah {{ fill:#6e7781; }} .ahh {{ fill:#bf8700; }}
.frame {{ fill:#f6f8fa; stroke:#d8dee4; }}
.k-agent {{ fill:#ddf4ff; stroke:#0969da; stroke-width:1.5; }}
.k-human {{ fill:#fff8c5; stroke:#bf8700; stroke-width:2; }}
.k-data  {{ fill:#f6f8fa; stroke:#8c959f; stroke-width:1.5; }}
.k-bad   {{ fill:#ffebe9; stroke:#cf222e; stroke-width:1.5; }}
.k-good  {{ fill:#dafbe1; stroke:#1a7f37; stroke-width:1.5; }}
.k-plain {{ fill:#ffffff; stroke:#8c959f; stroke-width:1.5; }}
.k-ext   {{ fill:#fbefff; stroke:#8250df; stroke-width:1.5; }}
@media (prefers-color-scheme: dark) {{
.card {{ fill:#0d1117; stroke:#30363d; }}
.t {{ fill:#e6edf3; }} .s {{ fill:#9198a1; }} .cap {{ fill:#9198a1; }}
.lbl {{ fill:#c9d1d9; stroke:#0d1117; }} .lblh {{ fill:#e3b341; stroke:#0d1117; }}
.e {{ stroke:#8b949e; }} .eh {{ stroke:#d29922; }} .ed {{ stroke:#6e7681; }}
.ah {{ fill:#8b949e; }} .ahh {{ fill:#d29922; }}
.frame {{ fill:#161b22; stroke:#30363d; }}
.k-agent {{ fill:#0c2d6b; stroke:#58a6ff; }}
.k-human {{ fill:#3d2e00; stroke:#d29922; }}
.k-data  {{ fill:#161b22; stroke:#6e7681; }}
.k-bad   {{ fill:#490202; stroke:#ff7b72; }}
.k-good  {{ fill:#033a16; stroke:#3fb950; }}
.k-plain {{ fill:#0d1117; stroke:#6e7681; }}
.k-ext   {{ fill:#2d1b4e; stroke:#bc8cff; }}
}}
"""

KIND_NAMES = {
    "agent": "Agent or tool",
    "human": "Human decides",
    "data": "Data or file",
    "bad": "Stop or error",
    "good": "Outcome",
    "ext": "External system",
    "plain": "Step",
}


class Node:
    def __init__(self, nid, x, y, w, h, title, sub, kind):
        self.id, self.x, self.y, self.w, self.h = nid, x, y, w, h
        self.title, self.sub, self.kind = title, sub, kind

    def anchor(self, side, off=0.0):
        if side == "r":
            return (self.x + self.w, self.y + self.h / 2 + off)
        if side == "l":
            return (self.x, self.y + self.h / 2 + off)
        if side == "t":
            return (self.x + self.w / 2 + off, self.y)
        return (self.x + self.w / 2 + off, self.y + self.h)


class Diagram:
    def __init__(self, name, title, desc, cw=190, ch=104, nw=156, nh=62, ox=28, oy=28):
        self.name, self.title, self.desc = name, title, desc
        self.cw, self.ch, self.nw, self.nh, self.ox, self.oy = cw, ch, nw, nh, ox, oy
        self.nodes: dict[str, Node] = {}
        self.edges: list[str] = []
        self.frames: list[str] = []
        self.texts: list[str] = []
        self.pts: list[tuple[float, float]] = []
        self.legend: list[str] = []
        self.warn: list[str] = []
        self.names: dict[str, str] = {}

    # ---- placement -------------------------------------------------
    def node(
        self, nid, col, row, title, sub="", kind="agent", w=None, h=None, dx=0, dy=0
    ):
        w = w or self.nw
        h = h or self.nh
        x = self.ox + col * self.cw + dx + (self.nw - w) / 2
        y = self.oy + row * self.ch + dy + (self.nh - h) / 2
        n = Node(nid, x, y, w, h, title, sub, kind)
        self.nodes[nid] = n
        for line in title.split("\n"):
            if len(line) * 7.1 > w - 14:
                self.warn.append(f"{nid}: title '{line}' wide")
        for line in sub.split("\n"):
            if len(line) * 5.9 > w - 12:
                self.warn.append(f"{nid}: sub '{line}' wide")
        nlines = (
            len(title.split("\n")) * 17 + (len(sub.split("\n")) * 14 if sub else 0) + 16
        )
        if nlines > h:
            self.warn.append(f"{nid}: tall text {nlines}>{h}")
        self.pts += [(x, y), (x + w, y + h)]
        return n

    # ---- edges -----------------------------------------------------
    def _path(self, pts, kind):
        r = 9
        d = f"M{pts[0][0]:.1f} {pts[0][1]:.1f}"
        for i in range(1, len(pts) - 1):
            p0, p1, p2 = pts[i - 1], pts[i], pts[i + 1]
            v1 = (p1[0] - p0[0], p1[1] - p0[1])
            v2 = (p2[0] - p1[0], p2[1] - p1[1])
            l1 = (v1[0] ** 2 + v1[1] ** 2) ** 0.5 or 1
            l2 = (v2[0] ** 2 + v2[1] ** 2) ** 0.5 or 1
            rr = min(r, l1 / 2, l2 / 2)
            a = (p1[0] - v1[0] / l1 * rr, p1[1] - v1[1] / l1 * rr)
            b = (p1[0] + v2[0] / l2 * rr, p1[1] + v2[1] / l2 * rr)
            d += f" L{a[0]:.1f} {a[1]:.1f} Q{p1[0]:.1f} {p1[1]:.1f} {b[0]:.1f} {b[1]:.1f}"
        d += f" L{pts[-1][0]:.1f} {pts[-1][1]:.1f}"
        return d

    def edge(
        self,
        a,
        b,
        label="",
        kind="e",
        frm=None,
        to=None,
        via=None,
        fo=0.0,
        to_off=0.0,
        lpos=None,
        ldx=0,
        ldy=0,
        arrow=True,
        mx=None,
        my=None,
        lseg=None,
    ):
        na, nb = self.nodes[a], self.nodes[b]
        if frm is None or to is None:
            if (
                abs(na.y + na.h / 2 - (nb.y + nb.h / 2)) < 2
                or nb.x >= na.x + na.w - 1
                or nb.x + nb.w <= na.x + 1
            ):
                if nb.x > na.x:
                    frm, to = "r", "l"
                elif nb.x < na.x:
                    frm, to = "l", "r"
                else:
                    frm, to = ("b", "t") if nb.y > na.y else ("t", "b")
            else:
                frm, to = ("b", "t") if nb.y > na.y else ("t", "b")
        p0 = na.anchor(frm, fo)
        p1 = nb.anchor(to, to_off)
        if via is not None:
            pts = [p0] + [tuple(v) for v in via] + [p1]
        else:
            pts = [p0]
            if frm in "rl" and to in "rl":
                if abs(p0[1] - p1[1]) > 1:
                    xm = (p0[0] + p1[0]) / 2 if mx is None else mx
                    pts += [(xm, p0[1]), (xm, p1[1])]
            elif frm in "tb" and to in "tb":
                if abs(p0[0] - p1[0]) > 1:
                    ym = (p0[1] + p1[1]) / 2 if my is None else my
                    pts += [(p0[0], ym), (p1[0], ym)]
            elif frm in "rl" and to in "tb":
                pts += [(p1[0], p0[1])]
            else:
                pts += [(p0[0], p1[1])]
            pts.append(p1)
        # drop collinear duplicates
        clean = [pts[0]]
        for p in pts[1:]:
            if abs(p[0] - clean[-1][0]) > 0.5 or abs(p[1] - clean[-1][1]) > 0.5:
                clean.append(p)
        pts = clean
        self.pts += pts
        cls = {"e": ("e", "ah"), "eh": ("eh", "ahh"), "ed": ("ed", "ah")}[kind]
        mk = "ah" if cls[1] == "ah" else "ahh"
        mid = f' marker-end="url(#{mk})"' if arrow else ""
        self.edges.append(f'<path class="{cls[0]}" d="{self._path(pts, kind)}"{mid}/>')
        if label:
            # label at midpoint of the longest segment
            best, bi = -1, 0
            for i in range(len(pts) - 1):
                L = abs(pts[i + 1][0] - pts[i][0]) + abs(pts[i + 1][1] - pts[i][1])
                if L > best:
                    best, bi = L, i
            if lseg == "last":
                bi = len(pts) - 2
                best = abs(pts[-1][0] - pts[-2][0]) + abs(pts[-1][1] - pts[-2][1])
            elif lseg == "first":
                bi = 0
                best = abs(pts[1][0] - pts[0][0]) + abs(pts[1][1] - pts[0][1])
            if lpos:
                lx, ly = lpos
            else:
                lx = (pts[bi][0] + pts[bi + 1][0]) / 2
                ly = (pts[bi][1] + pts[bi + 1][1]) / 2
            lx += ldx
            ly += ldy
            horiz = abs(pts[bi + 1][1] - pts[bi][1]) < 1
            if lpos is None and ldy == 0 and horiz:
                ly -= 7
            elif lpos is None and ldx == 0 and not horiz:
                lx += 7
            cl = "lblh" if kind == "eh" else "lbl"
            anchor = "middle" if horiz or lpos else "start"
            half = len(label) * 6.0
            if anchor == "middle":
                self.pts += [(lx - half / 2, ly - 8), (lx + half / 2, ly + 6)]
            else:
                self.pts += [(lx, ly - 8), (lx + half, ly + 6)]
            self.texts.append(
                f'<text class="{cl}" x="{lx:.1f}" y="{ly + 4:.1f}" text-anchor="{anchor}">{escape(label)}</text>'
            )
            if len(label) * 5.9 > best - 6 and horiz:
                self.warn.append(f"edge {a}->{b}: label '{label}' longer than segment")

    def loop(self, a, b, side="t", dy=30, label="", kind="eh", fo=0.0, to_off=0.0):
        na, nb = self.nodes[a], self.nodes[b]
        if side == "t":
            y = min(na.y, nb.y) - dy
        else:
            y = max(na.y + na.h, nb.y + nb.h) + dy
        via = [(na.x + na.w / 2 + fo, y), (nb.x + nb.w / 2 + to_off, y)]
        self.edge(a, b, label, kind, side, side, via, fo, to_off)

    # ---- decorations -----------------------------------------------
    def frame(self, ids, label="", pad=16, top=22, bot=0):
        ns = [self.nodes[i] for i in ids]
        x0 = min(n.x for n in ns) - pad
        y0 = min(n.y for n in ns) - pad - top
        x1 = max(n.x + n.w for n in ns) + pad
        y1 = max(n.y + n.h for n in ns) + pad + bot
        self.frames.append(
            f'<rect class="frame" x="{x0:.1f}" y="{y0:.1f}" width="{x1 - x0:.1f}" height="{y1 - y0:.1f}" rx="12"/>'
        )
        if label:
            self.frames.append(
                f'<text class="cap" x="{x0 + 14:.1f}" y="{y0 + 17:.1f}">{escape(label.upper())}</text>'
            )
        self.pts += [(x0, y0), (x1, y1)]

    def text(self, x, y, s, cls="s", anchor="middle"):
        self.texts.append(
            f'<text class="{cls}" x="{x:.1f}" y="{y:.1f}" text-anchor="{anchor}">{escape(s)}</text>'
        )
        self.pts += [(x - 40, y - 12), (x + 40, y + 4)]

    def note(self, nid, text, dy=18):
        n = self.nodes[nid]
        self.text(n.x + n.w / 2, n.y + n.h + dy, text, "s")

    # ---- output ----------------------------------------------------
    def svg(self):
        xs = [p[0] for p in self.pts]
        ys = [p[1] for p in self.pts]
        x0, y0 = min(xs) - 24, min(ys) - 24
        x1, y1 = max(xs) + 24, max(ys) + 24
        legend_h = 0
        kinds = []
        for n in self.nodes.values():
            if n.kind not in kinds:
                kinds.append(n.kind)
        order = ["human", "agent", "data", "ext", "good", "bad", "plain"]
        kinds = [k for k in order if k in kinds]
        leg = []
        if len(kinds) > 1:
            legend_h = 34
            lx = x0 + 24
            ly = y1 + 6
            for k in kinds:
                leg.append(
                    f'<rect class="k-{k}" x="{lx:.1f}" y="{ly:.1f}" width="22" height="14" rx="4"/>'
                )
                leg.append(
                    f'<text class="s" x="{lx + 30:.1f}" y="{ly + 11:.1f}">{self.names.get(k, KIND_NAMES[k])}</text>'
                )
                lx += 30 + len(self.names.get(k, KIND_NAMES[k])) * 6 + 22
            x1 = max(x1, lx)
        W, H = x1 - x0, y1 - y0 + legend_h
        out = [
            f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{x0:.1f} {y0:.1f} {W:.1f} {H:.1f}" role="img" aria-labelledby="t d">',
            f'<title id="t">{escape(self.title)}</title>',
            f'<desc id="d">{escape(self.desc)}</desc>',
            f"<style>{CSS}</style>",
            "<defs>"
            '<marker id="ah" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto"><path class="ah" d="M0 0L10 5L0 10z"/></marker>'
            '<marker id="ahh" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto"><path class="ahh" d="M0 0L10 5L0 10z"/></marker>'
            "</defs>",
            f'<rect class="card" x="{x0 + 0.5:.1f}" y="{y0 + 0.5:.1f}" width="{W - 1:.1f}" height="{H - 1:.1f}" rx="14"/>',
        ]
        out += self.frames
        out += self.edges
        for n in self.nodes.values():
            out.append(
                f'<rect class="k-{n.kind}" x="{n.x:.1f}" y="{n.y:.1f}" width="{n.w}" height="{n.h}" rx="10"/>'
            )
            tl = n.title.split("\n")
            sl = n.sub.split("\n") if n.sub else []
            total = len(tl) * 16 + len(sl) * 14
            ty = n.y + (n.h - total) / 2 + 12
            for i, line in enumerate(tl):
                out.append(
                    f'<text class="t" x="{n.x + n.w / 2:.1f}" y="{ty + i * 16:.1f}" text-anchor="middle">{escape(line)}</text>'
                )
            for i, line in enumerate(sl):
                out.append(
                    f'<text class="s" x="{n.x + n.w / 2:.1f}" y="{ty + len(tl) * 16 + i * 14 + 1:.1f}" text-anchor="middle">{escape(line)}</text>'
                )
        out += self.texts
        out += leg
        out.append("</svg>")
        return "\n".join(out)
