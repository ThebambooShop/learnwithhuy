#!/usr/bin/env python3
"""figgen — chuyển flowchart mermaid/DSL trong bài viết learnwithhuy thành figure SVG.

Layout: layered LR snake (tầng xếp ngang, tràn thì xuống hàng), connector vuông góc
bo góc, back-edge nét đứt vòng ngoài hàng, decision là diamond accent. Màu dùng
CSS vars của site (var(--surface-2)...) → tự thích ứng dark mode.

Dùng:
  python3 tools/figgen.py inline src/content/posts/chuong-trinh-harness-engineer.md
  python3 tools/figgen.py specs tools/ascii_specs.json
  python3 tools/figgen.py preview [post.md]
"""
from __future__ import annotations

import re
import sys
import json
import html as html_mod
from dataclasses import dataclass, field
from pathlib import Path

MAXW = 680      # budget ngang (prose ~690px, trừ padding .fig)
GAP_X = 44      # khoảng ngang giữa 2 tầng
GAP_Y = 16      # khoảng dọc giữa node cùng tầng
ROW_GAP = 56    # khoảng giữa 2 hàng snake (chứa connector vòng)
PAD = 14
LANE = 20       # làn route back-edge dưới hàng
CLUSTER_PAD_X = 16
CLUSTER_TITLE_H = 30

CHAR_W = {'upper': 8.6, 'digit': 8.2, 'lower': 7.0, 'space': 4.4, 'other': 5.2}
FONT_MAIN, FONT_SUB, FONT_EDGE = 13, 11, 10.5
LINE_MAIN, LINE_SUB = 17, 14.5


def text_w(s: str, size: float = FONT_MAIN) -> float:
    scale = size / FONT_MAIN
    w = 0.0
    for c in s:
        if c.isupper():
            w += CHAR_W['upper']
        elif c.isdigit():
            w += CHAR_W['digit']
        elif c == ' ':
            w += CHAR_W['space']
        elif c.islower():
            w += CHAR_W['lower']
        else:
            w += CHAR_W['other']
    return w * scale


# ---------------------------------------------------------------- model

@dataclass
class GNode:
    id: str
    lines: list = field(default_factory=list)
    kind: str = 'rect'
    w: float = 0.0
    h: float = 0.0
    x: float = 0.0
    y: float = 0.0
    layer: int = 0
    cluster: int = -1

    cx = property(lambda s: s.x + s.w / 2)
    cy = property(lambda s: s.y + s.h / 2)
    right = property(lambda s: s.x + s.w)
    bottom = property(lambda s: s.y + s.h)


@dataclass
class GEdge:
    src: str
    dst: str
    label: str = ''
    style: str = 'solid'  # solid | open | back
    pts: list = field(default_factory=list)


@dataclass
class Cluster:
    title: str
    members: list
    x: float = 0.0
    y: float = 0.0
    w: float = 0.0
    h: float = 0.0


class Graph:
    def __init__(self):
        self.nodes: dict[str, GNode] = {}
        self.edges: list[GEdge] = []
        self.clusters: list[Cluster] = []
        self.row_of: dict[str, int] = {}
        self.row_bottom: dict[str, float] = {}
        self.row_gap_y: dict[str, float] = {}  # khoảng giữa hàng này và hàng kế

    def node(self, nid, label=None, kind='rect'):
        if nid not in self.nodes:
            self.nodes[nid] = GNode(id=nid, lines=[nid])
        n = self.nodes[nid]
        if label is not None:
            n.lines = [l.strip() for l in label.split('<br/>') if l.strip()] or [nid]
            n.kind = kind
        return n


# ---------------------------------------------------------------- parser mermaid

NODE_PAT = (r'(?:\["([^"]*)"\]'            # rect quote
            r'|\[([^\]"{(]*)\]'            # rect trần
            r'|\{"([^"]*)"\}'              # diamond quote
            r'|\{([^\}"(]*)\}'             # diamond trần
            r'|\(\["([^"]*)"\]\)'          # stadium quote
            r'|\(\[([^\]"]*)\]\))')        # stadium trần
ID_PAT = r'([A-Za-z0-9_][\w-]*)'
EDGE_LINE = re.compile(
    r'^' + ID_PAT + NODE_PAT + r'?'
    r'\s*'
    r"(-->\s*\|\"?[^|]*\"?\||--[^->]*-->|-->|---)"
    r'\s*'
    r'([A-Za-z0-9_][\w-]*)' + NODE_PAT + r'?'
    r'\s*$')
NODE_LINE = re.compile(r'^' + ID_PAT + NODE_PAT + r'$')
DIR_RE = re.compile(r'^flowchart\s+(LR|TB|TD|RL|BT)', re.I)


def _apply_node_pat(g, m, base):
    """base = index 1-based của group id; 6 group kế là 6 dạng nhãn."""
    nid = m.group(base)
    labels = [m.group(base + i) for i in range(1, 7)]
    present = [(i, l) for i, l in enumerate(labels) if l is not None]
    if present:
        i, label = present[0]
        kind = 'diamond' if i in (2, 3) else ('stadium' if i in (4, 5) else 'rect')
        g.node(nid, label, kind)
    else:
        g.node(nid)
    return nid


def parse_mermaid(src: str) -> Graph:
    g = Graph()
    cur_cluster = None
    for raw in src.splitlines():
        line = raw.strip()
        if not line or line.startswith('%%'):
            continue
        m = DIR_RE.match(line)
        if m:
            g.dir = 'TB' if m.group(1).upper() in ('TB', 'TD') else 'LR'
            continue
        if line.startswith('subgraph'):
            rest = line[len('subgraph'):].strip()
            mm = re.match(r'([\w-]+)\s*(?:\["([^"]*)"\])?', rest)
            label = (mm.group(2) if mm and mm.group(2) else mm.group(1)) if mm else rest
            g.clusters.append(Cluster(title=label, members=[]))
            cur_cluster = len(g.clusters) - 1
            continue
        if line == 'end':
            cur_cluster = None
            continue

        m = EDGE_LINE.match(line)
        if m:
            src_id = _apply_node_pat(g, m, 1)
            dst_id = _apply_node_pat(g, m, 9)
            op = m.group(8).strip()
            style, label = 'solid', ''
            lm = re.match(r'^-->\s*\|"?([^|]*?)"?\|$', op)
            if lm:
                label = lm.group(1).strip().strip('"')
            elif op == '---':
                style = 'open'
            elif op.endswith('-->') and op.startswith('--'):
                label = op[2:-3].strip().strip('"')
            g.edges.append(GEdge(src=src_id, dst=dst_id, label=label, style=style))
            if cur_cluster is not None:
                for nid in (src_id, dst_id):
                    if nid not in g.clusters[cur_cluster].members:
                        g.clusters[cur_cluster].members.append(nid)
                        g.nodes[nid].cluster = cur_cluster
            continue

        m = NODE_LINE.match(line)
        if m:
            nid = _apply_node_pat(g, m, 1)
            if cur_cluster is not None and nid not in g.clusters[cur_cluster].members:
                g.clusters[cur_cluster].members.append(nid)
                g.nodes[nid].cluster = cur_cluster
            continue

        print(f'  [parse-bỏ qua] {line[:70]}')
    return g


# ---------------------------------------------------------------- DSL spec

def parse_spec(spec: dict) -> Graph:
    g = Graph()
    for nd in spec['nodes']:
        g.node(nd['id'], nd['label'], nd.get('kind', 'rect'))
    for e in spec['edges']:
        g.edges.append(GEdge(src=e[0], dst=e[1],
                             label=e[2] if len(e) > 2 and e[2] else '',
                             style=(e[3] if len(e) > 3 and e[3] else 'solid')))
    for cs in spec.get('clusters', []):
        g.clusters.append(Cluster(title=cs['title'], members=cs['members']))
        for mid in cs['members']:
            g.nodes[mid].cluster = len(g.clusters) - 1
    return g


# ---------------------------------------------------------------- layout core

def _find_back_edges(g: Graph) -> set:
    adj = {}
    for e in g.edges:
        adj.setdefault(e.src, []).append(e)
    color, back = {}, set()

    def dfs(u):
        color[u] = 1
        for e in adj.get(u, []):
            v = e.dst
            if v == u:
                back.add(id(e))
                continue
            c = color.get(v, 0)
            if c == 1:
                back.add(id(e))
            elif c == 0:
                dfs(v)
        color[u] = 2

    entry = [n for n in g.nodes if n not in {e.dst for e in g.edges}] or list(g.nodes)
    for r in entry:
        if color.get(r, 0) == 0:
            dfs(r)
    for n in g.nodes:
        if color.get(n, 0) == 0:
            dfs(n)
    return back


def _size_nodes(g: Graph):
    for n in g.nodes.values():
        main, subs = n.lines[0], n.lines[1:]
        w = max([text_w(main)] + [text_w(s, FONT_SUB) for s in subs]) + 30
        h = 11 + LINE_MAIN + len(subs) * LINE_SUB + 9
        if n.kind == 'diamond':
            w = max([text_w(main, 11.5)] + [text_w(s, 9.5) for s in subs]) + 54
            h = 16 + LINE_MAIN + len(subs) * LINE_SUB + 14
        elif n.kind == 'stadium':
            w += 16
        n.w, n.h = round(w), round(h)


def _layer_and_order(g: Graph, back_ids: set):
    """trả về list tầng (mỗi tầng = list node id)"""
    layer = {nid: 0 for nid in g.nodes}
    for _ in range(len(g.nodes) + 2):
        changed = False
        for e in g.edges:
            if id(e) in back_ids:
                continue
            if layer[e.src] + 1 > layer[e.dst]:
                layer[e.dst] = layer[e.src] + 1
                changed = True
        if not changed:
            break
    by_layer = {}
    for nid, l in layer.items():
        by_layer.setdefault(l, []).append(nid)
    # sắp trong tầng: barycenter 2 lượt
    def sweep(order_map, forward=True):
        pairs = sorted(order_map) if forward else sorted(order_map, reverse=True)
        for l in pairs:
            nbr = {}
            for e in g.edges:
                if id(e) in back_ids:
                    continue
                a, b = (e.src, e.dst) if forward else (e.dst, e.src)
                if layer[a] == l:
                    others = order_map.get(layer[b], [])
                    if b in others:
                        nbr.setdefault(a, []).append(others.index(b))
            order_map[l] = sorted(
                order_map[l],
                key=lambda x: (sum(nbr[x]) / len(nbr[x]) if nbr.get(x) else order_map[l].index(x), x))
        return order_map
    by_layer = sweep(by_layer, True)
    by_layer = sweep(by_layer, False)
    return [by_layer[l] for l in sorted(by_layer)]


def _place_rows(g: Graph, layers: list, x_off=0.0, y_off=0.0, width_budget=MAXW):
    """xếp các tầng thành hàng snake; trả (metas, inner_width).
    gap giữa 2 tầng nở theo label edge dài nhất bắc qua gap đó."""
    # gap_w theo tầng nguồn
    gap_w: dict[int, float] = {}
    layer_of = {}
    for li, lids in enumerate(layers):
        for nid in lids:
            layer_of[nid] = li
    for e in g.edges:
        u, v = g.nodes[e.src], g.nodes[e.dst]
        lu, lv = layer_of.get(e.src), layer_of.get(e.dst)
        if lu is None or lv is None or lv != lu + 1:
            continue
        need = text_w(e.label, FONT_EDGE) + 18 if e.label else 0
        # cần của 2 nhánh hành lang dọc: label đặt giữa gap
        gap_w[lu] = max(gap_w.get(lu, GAP_X), max(GAP_X, need))
    rows, x, cur = [], 0.0, []
    cur_gap_total = 0.0
    for li, lids in enumerate(layers):
        lw = max(g.nodes[i].w for i in lids)
        gw = gap_w.get(li - 1, GAP_X) if cur else 0.0
        if cur and x + gw + lw > width_budget:
            rows.append(cur)
            cur, x, gw = [], 0.0, 0.0
        cur.append((lids, lw))
        x += gw + lw
    if cur:
        rows.append(cur)

    metas = []
    y = y_off
    for row in rows:
        rh = max(sum(g.nodes[i].h for i in lids) + GAP_Y * (len(lids) - 1) for lids, _ in row)
        xx = x_off
        for ci, (lids, lw) in enumerate(row):
            stacked = sum(g.nodes[i].h for i in lids) + GAP_Y * (len(lids) - 1)
            yy = y + (rh - stacked) / 2
            for nid in lids:
                n = g.nodes[nid]
                n.x, n.y = round(xx), round(yy)
                g.row_of[nid] = len(metas)
                yy += n.h + GAP_Y
            # khoảng cách tới cột kế = gap_w của tầng hiện tại
            xx += lw + (gap_w.get(layer_of[lids[0]], GAP_X) if ci < len(row) - 1 else 0)
        rb = max(g.nodes[i].bottom for lids, _ in row for i in lids)
        metas.append((y, rb))
        y = rb + ROW_GAP
    last_i = len(metas) - 1
    for i, (top, rb) in enumerate(metas):
        for nid, r in g.row_of.items():
            if r == i:
                g.row_bottom[nid] = rb
                g.row_gap_y[nid] = rb + ROW_GAP / 2 if i < last_i else rb + 26
    g._gap_w = gap_w
    g._layer_of = layer_of
    inner_w = max(
        sum(g.nodes[i].w for lids, _ in row for i in lids)
        + sum(gap_w.get(layer_of[row[ci][0][0]], GAP_X) for ci in range(len(row) - 1))
        for row in rows)
    return metas, inner_w


def layout(g: Graph):
    _size_nodes(g)
    back = _find_back_edges(g)
    g._back = back
    if g.clusters:
        _layout_clusters(g)
    else:
        layers = _layer_and_order(g, back)
        _place_rows(g, layers)
    _route(g)


def _layout_clusters(g: Graph):
    ext = [nid for nid, n in g.nodes.items() if n.cluster < 0]
    y = 0.0
    inner_ws = []
    ext_layers = []
    for ci, c in enumerate(g.clusters):
        members = set(c.members)
        sub_edges = [e for e in g.edges if e.src in members and e.dst in members]
        sub_back = {id(e) for e in sub_edges if id(e) in g._back}
        # tầng trong cluster
        layer = {nid: 0 for nid in members}
        for _ in range(len(members) + 2):
            changed = False
            for e in sub_edges:
                if id(e) in sub_back:
                    continue
                if layer[e.src] + 1 > layer[e.dst]:
                    layer[e.dst] = layer[e.src] + 1
                    changed = True
            if not changed:
                break
        by_layer = {}
        for nid in members:
            by_layer.setdefault(layer[nid], []).append(nid)
        # row_of toàn cục phải tạm clear trước mỗi cluster
        for nid in members:
            g.row_of.pop(nid, None)
        layers = [by_layer[l] for l in sorted(by_layer)]
        metas, inner_w = _place_rows(g, layers, x_off=CLUSTER_PAD_X,
                                     y_off=y + CLUSTER_TITLE_H, width_budget=MAXW - 32)
        rb = max(m[1] for m in metas)
        c.x, c.y = 0.0, y
        c.w, c.h = inner_w + CLUSTER_PAD_X * 2, rb + 12 - y
        inner_ws.append(c.w)
        y = rb + 44
    # external nodes: hàng riêng dưới cùng (hoặc trên nếu là nguồn thuần)
    if ext:
        ext_layers = [[nid] for nid in ext]  # mỗi external một tầng, xếp ngang 1 hàng
        # gộp external vào 1 tầng duy nhất
        row = [[nid for nid in ext]]
        # clear row_of cho ext
        for nid in ext:
            g.row_of.pop(nid, None)
        metas, iw = _place_rows(g, row, x_off=0.0, y_off=y + 6)
        inner_ws.append(iw)
        y = metas[-1][1] + 10
    g._canvas_w = max(inner_ws) if inner_ws else MAXW


# ---------------------------------------------------------------- routing

def _rp(pts, r=8):
    if len(pts) == 2:
        return f'M {pts[0][0]:.0f} {pts[0][1]:.0f} L {pts[1][0]:.0f} {pts[1][1]:.0f}'
    d = [f'M {pts[0][0]:.0f} {pts[0][1]:.0f}']
    for i in range(1, len(pts) - 1):
        p0, p1, p2 = pts[i - 1], pts[i], pts[i + 1]
        v1 = (p1[0] - p0[0], p1[1] - p0[1])
        v2 = (p2[0] - p1[0], p2[1] - p1[1])
        l1 = max((v1[0] ** 2 + v1[1] ** 2) ** 0.5, 0.01)
        l2 = max((v2[0] ** 2 + v2[1] ** 2) ** 0.5, 0.01)
        rr = min(r, l1 / 2, l2 / 2)
        a = (p1[0] - v1[0] / l1 * rr, p1[1] - v1[1] / l1 * rr)
        b = (p1[0] + v2[0] / l2 * rr, p1[1] + v2[1] / l2 * rr)
        d.append(f'L {a[0]:.0f} {a[1]:.0f} Q {p1[0]:.0f} {p1[1]:.0f} {b[0]:.0f} {b[1]:.0f}')
    d.append(f'L {pts[-1][0]:.0f} {pts[-1][1]:.0f}')
    return ' '.join(d)


SPREAD = [0.5, 0.25, 0.75, 0.12, 0.88, 0.38, 0.62]
EXIT_OFF = [0, 13, -13, 26, -26]


def _route(g: Graph):
    entry_left: dict[str, int] = {}
    entry_top: dict[str, int] = {}
    entry_bottom: dict[str, int] = {}
    pair_seen: dict[tuple, int] = {}
    back_lane: dict[int, float] = {}
    for e in g.edges:
        u, v = g.nodes[e.src], g.nodes[e.dst]
        is_back = id(e) in g._back
        if is_back:
            e.style = 'back'
        pts = None
        pkey = (min(e.src, e.dst), max(e.src, e.dst))
        pi = pair_seen.get(pkey, 0)
        pair_seen[pkey] = pi + 1

        if e.src == e.dst:  # self-loop bên phải
            mx = u.right + 26
            my = u.bottom + 24
            pts = [(u.right, u.cy - 8), (mx, u.cy - 8), (mx, my), (u.cx + 12, my), (u.cx + 12, u.bottom)]
            e._selfloop = True
        elif is_back:
            if g.row_of.get(e.src) == g.row_of.get(e.dst):
                lane = back_lane.get(g.row_of.get(e.src, -1), 0)
                ly = g.row_bottom[e.src] + LANE + lane * 15
                k = entry_bottom.get(v.id, 0)
                ex = v.x + v.w * SPREAD[min(k, 6)]
                pts = [(u.cx, u.bottom), (u.cx, ly), (ex, ly), (ex, v.bottom)]
                entry_bottom[v.id] = k + 1
                back_lane[g.row_of[e.src]] = lane + 1
            else:
                my = g.row_gap_y.get(e.dst, g.row_bottom[e.dst] + 28)
                k = entry_bottom.get(v.id, 0)
                ex = v.x + v.w * SPREAD[min(k, 6)]
                pts = [(u.cx, u.bottom), (u.cx, my), (ex, my), (ex, v.bottom)]
                entry_bottom[v.id] = k + 1
        elif u.cluster != v.cluster:
            my = (u.bottom + v.y) / 2
            pts = [(u.cx, u.bottom), (u.cx, my), (v.cx, my), (v.cx, v.y)]
        elif g.row_of.get(e.src) != g.row_of.get(e.dst):
            # wrap qua hàng: xuống gap rồi ngang; rải x vào đỉnh v nếu nhiều nhánh
            my = g.row_gap_y.get(e.src, u.bottom + 28)
            k = entry_top.get(v.id, 0)
            ex = v.x + v.w * SPREAD[min(k, 6)]
            pts = [(u.cx, u.bottom), (u.cx, my), (ex, my), (ex, v.y)]
            entry_top[v.id] = k + 1
        else:
            # cùng hàng: fan-in rải điểm vào cạnh trái; cặp song song lệch exit
            k = entry_left.get(v.id, 0)
            ey = v.y + v.h * SPREAD[min(k, 6)]
            exit_y = u.cy + EXIT_OFF[min(pi, 4)]
            gw = getattr(g, '_gap_w', {}).get(getattr(g, '_layer_of', {}).get(e.src, 0), GAP_X)
            mid = u.right + gw / 2
            if abs(exit_y - ey) < 1:
                pts = [(u.right, exit_y), (v.x, ey)]
            else:
                pts = [(u.right, exit_y), (mid, exit_y), (mid, ey), (v.x, ey)]
            entry_left[v.id] = k + 1
        # thẳng hàng back-edge gần thẳng đứng (tránh khúc vài px)
        if (pts and len(pts) == 4 and pts[0][0] == pts[1][0] and pts[2][0] == pts[3][0]
                and abs(pts[0][0] - pts[2][0]) < 8):
            cx = pts[2][0]
            pts = [(cx, pts[0][1]), (cx, pts[3][1])]
        e.pts = pts


def _label_lines(label, max_chars=18):
    if len(label) <= max_chars:
        return [label]
    words = label.split()
    l1 = []
    while words and len(' '.join(l1)) < max_chars:
        l1.append(words.pop(0))
    rest = ' '.join(words)
    return [' '.join(l1), rest] if rest else [' '.join(l1)]


# ---------------------------------------------------------------- emit

def esc(s):
    return html_mod.escape(s, quote=False)


FIGNUM = [0]


def _edge_label_rects(g: Graph):
    """tính vị trí mọi nhãn cạnh trước, để bounds viewBox bao trùm cả nhãn"""
    rects = []
    label_band: dict[int, int] = {}
    for e in g.edges:
        if not e.label:
            continue
        anchor = 'middle'
        if getattr(e, '_selfloop', False):
            u = g.nodes[e.src]
            mx = u.cx + 12
            anchor = 'start'
            lines = _label_lines(e.label, 22)
            lw = max(text_w(l, FONT_EDGE) for l in lines) + 8
            lh = 13 * len(lines) + 6
            lx, ly = mx - 4, u.bottom + 28
        else:
            pts = e.pts
            best = None
            for i in range(len(pts) - 1):
                (xa, ya), (xb, yb) = pts[i], pts[i + 1]
                length = abs(xb - xa) + abs(yb - ya)
                if best is None or length > best[0]:
                    best = (length, (xa, ya), (xb, yb), i)
            _, p0, p1, _i = best
            horiz = abs(p1[0] - p0[0]) >= abs(p1[1] - p0[1])
            lines = _label_lines(e.label)
            lw = max(text_w(l, FONT_EDGE) for l in lines) + 10
            lh = 13 * len(lines) + 6
            if horiz:
                mx, my = (p0[0] + p1[0]) / 2, (p0[1] + p1[1]) / 2
                band = int(my // 20)
                used = label_band.get(band, 0)
                label_band[band] = used + 1
                my += [0, 17, -17, 34, -34][min(used, 4)]
                lx, ly = mx - lw / 2, my - lh / 2
            else:
                mx = (p0[0] + p1[0]) / 2
                band = int(mx // 24) * 1000 + int(min(p0[1], p1[1]) // 60)
                used = label_band.get(band, 0)
                label_band[band] = used + 1
                t = [0.5, 0.28, 0.72, 0.14, 0.86][min(used, 4)]
                my = min(p0[1], p1[1]) + abs(p1[1] - p0[1]) * t
                lx, ly = mx - lw / 2, my - lh / 2
        rects.append([lx, ly, lw, lh, mx, anchor, lines])
    # đẩy nhãn ra khỏi mọi node nó giao (node vẽ sau sẽ đè chữ)
    for r in rects:
        lx, ly, lw, lh, mx, anchor, lines = r
        for n in g.nodes.values():
            if lx < n.right + 4 and lx + lw > n.x - 4 and ly < n.bottom + 2 and ly + lh > n.y - 2:
                go_left = (n.x - 8) - (lx + lw)
                go_right = (n.right + 8) - lx
                shift = go_left if abs(go_left) <= abs(go_right) else go_right
                lx += shift
                if anchor == 'middle':
                    mx += shift
        r[0], r[1], r[4] = lx, ly, mx
    return rects


def emit(g: Graph, caption: str, aria: str = '') -> str:
    FIGNUM[0] += 1
    fid = f'fg{FIGNUM[0]}'
    label_rects = _edge_label_rects(g)
    xs, ys = [], []
    for n in g.nodes.values():
        xs += [n.x, n.right]
        ys += [n.y, n.bottom]
    for e in g.edges:
        for (x, y) in e.pts:
            xs.append(x)
            ys.append(y)
    for lx, ly, lw, lh, *_ in label_rects:
        xs += [lx, lx + lw]
        ys += [ly, ly + lh]
    for c in g.clusters:
        if c.w:
            xs += [c.x, c.x + c.w]
            ys += [c.y, c.y + c.h]
    x0 = min(min(xs) - PAD, 0)
    y0 = min(min(ys) - PAD, 0)
    w = max(xs) + PAD - x0
    h = max(ys) + PAD - y0

    o = []
    o.append(f'<svg class="fig-svg" viewBox="{x0:.0f} {y0:.0f} {w:.0f} {h:.0f}" '
             f'role="img" aria-label="{esc(aria or caption)}">')
    o.append(f'  <defs><marker id="{fid}-a" viewBox="0 0 10 10" refX="8.5" refY="5" '
             f'markerWidth="6.5" markerHeight="6.5" orient="auto-start-reverse">'
             f'<path class="svg-arrowhead" d="M0 0L10 5L0 10z"/></marker></defs>')

    for c in g.clusters:
        if not c.w:
            continue
        o.append(f'  <rect class="svg-cluster" x="{c.x:.0f}" y="{c.y:.0f}" width="{c.w:.0f}" height="{c.h:.0f}" rx="10"/>')
        o.append(f'  <text class="svg-cluster-title" x="{c.x + CLUSTER_PAD_X:.0f}" y="{c.y + 20:.0f}">{esc(c.title)}</text>')

    for e in g.edges:
        cls = 'svg-line'
        if e.style == 'back':
            cls = 'svg-line svg-line--back'
        elif e.style == 'open':
            cls = 'svg-line svg-line--open'
        marker = '' if e.style == 'open' else f' marker-end="url(#{fid}-a)"'
        o.append(f'  <path class="{cls}" d="{_rp(e.pts)}"{marker}/>')

    # nhãn cạnh (mask đè đường, node vẽ sau đè mask nếu chạm)
    for lx, ly, lw, lh, mx, anchor, lines in label_rects:
        o.append(f'  <rect class="svg-labelmask" x="{lx:.0f}" y="{ly:.0f}" width="{lw:.0f}" height="{lh:.0f}"/>')
        for i, l in enumerate(lines):
            o.append(f'  <text class="svg-edgelabel" x="{mx:.0f}" y="{ly + 11 + i * 13:.0f}" text-anchor="{anchor}">{esc(l)}</text>')

    for n in g.nodes.values():
        if n.kind == 'diamond':
            cx, cy = n.cx, n.cy
            o.append(f'  <polygon class="svg-box--accent" points="{cx:.0f},{n.y:.0f} {n.right:.0f},{cy:.0f} {cx:.0f},{n.bottom:.0f} {n.x:.0f},{cy:.0f}"/>')
        elif n.kind == 'stadium':
            o.append(f'  <rect class="svg-box" x="{n.x:.0f}" y="{n.y:.0f}" width="{n.w:.0f}" height="{n.h:.0f}" rx="{n.h / 2:.0f}"/>')
        else:
            o.append(f'  <rect class="svg-box" x="{n.x:.0f}" y="{n.y:.0f}" width="{n.w:.0f}" height="{n.h:.0f}" rx="8"/>')
        main, subs = n.lines[0], n.lines[1:]
        total = LINE_MAIN + len(subs) * LINE_SUB
        yy = n.cy - total / 2 + 4.5
        fs = ' style="font-size:11.5px"' if n.kind == 'diamond' else ''
        o.append(f'  <text x="{n.cx:.0f}" y="{yy:.0f}" text-anchor="middle"{fs}>{esc(main)}</text>')
        yy += LINE_MAIN
        for s in subs:
            o.append(f'  <text class="svg-sub" x="{n.cx:.0f}" y="{yy:.0f}" text-anchor="middle">{esc(s)}</text>')
            yy += LINE_SUB
    o.append('</svg>')
    return f'<figure class="fig">\n' + '\n'.join(o) + f'\n  <figcaption>{esc(caption)}</figcaption>\n</figure>'


def make_figure(src: str, caption: str, aria: str = '', is_mermaid: bool = True) -> str:
    g = parse_mermaid(src) if is_mermaid else parse_spec(src)
    layout(g)
    return emit(g, caption, aria)


# ---------------------------------------------------------------- commands

def write_preview(figs, out_dir='/tmp/figs'):
    p = Path(out_dir)
    p.mkdir(parents=True, exist_ok=True)
    css = (Path(__file__).resolve().parent.parent / 'src/styles/global.css').read_text()
    body = ['<!doctype html><meta charset="utf-8"><title>figs</title>',
            f'<style>{css}</style>',
            '<style>body{max-width:740px;margin:0 auto;padding:24px;font-family:sans-serif}</style>',
            '<body>']
    for i, f in enumerate(figs):
        body.append(f'<h4>— figure {i + 1} —</h4>')
        body.append(f)
    body.append('</body>')
    (p / 'index.html').write_text('\n'.join(body))
    return p / 'index.html'


def cmd_inline(post_path: str):
    p = Path(post_path)
    t = p.read_text()
    parts = re.split(r'^```mermaid\n(.*?)^```', t, flags=re.M | re.S)
    if len(parts) == 1:
        print('  không có block mermaid')
        return
    out = [parts[0]]
    n = 0
    for i in range(1, len(parts), 2):
        src, after = parts[i], parts[i + 1]
        n += 1
        heads = re.findall(r'^#{2,4}\s+(.+)$', ''.join(out), re.M)
        cap = re.sub(r'\s+', ' ', heads[-1].strip()) if heads else 'Sơ đồ'
        fig = make_figure(src, cap, cap, True)
        out.append(fig)
        out.append(after)
    p.write_text(''.join(out))
    print(f'  inline: {n} mermaid → figure trong {p.name}')


def cmd_specs(spec_path: str):
    specs = json.loads(Path(spec_path).read_text())
    for s in specs:
        fig = make_figure(s, s['caption'], s.get('aria', s['caption']), is_mermaid=False)
        p = Path(s['file'])
        t = p.read_text()
        old = s['find']
        if old not in t:
            print(f'  ⚠️ KHÔNG thấy block trong {p.name}: {old[:60]!r}...')
            continue
        p.write_text(t.replace(old, fig, 1))
        print(f'  ✓ {p.name}: {s["caption"][:60]}')


def cmd_preview(post_path: str | None):
    figs = []
    paths = [Path(post_path)] if post_path else sorted(Path('src/content/posts').glob('*.md'))
    for pp in paths:
        t = pp.read_text()
        for m in re.finditer(r'^```mermaid\n(.*?)^```', t, re.M | re.S):
            figs.append(make_figure(m.group(1), pp.stem, pp.stem, True))
    sp = Path('tools/ascii_specs.json')
    if sp.exists():
        for s in json.loads(sp.read_text()):
            figs.append(make_figure(s, s['caption'], s['caption'], is_mermaid=False))
    f = write_preview(figs)
    print(f'preview: {f} ({len(figs)} figures)')


def main():
    cmd = sys.argv[1] if len(sys.argv) > 1 else 'help'
    if cmd == 'inline':
        cmd_inline(sys.argv[2])
    elif cmd == 'specs':
        cmd_specs(sys.argv[2])
    elif cmd == 'preview':
        cmd_preview(sys.argv[2] if len(sys.argv) > 2 else None)
    else:
        print(__doc__)


if __name__ == '__main__':
    main()
