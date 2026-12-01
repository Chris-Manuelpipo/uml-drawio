"""Grid layout for activity diagrams: swimlanes (partitions) side by side, named
columns (x of the centre) and regular rows. Nodes are children of their lane: moving a
lane in draw.io also moves its content.
"""
from dio import Diagram, tw, up, LH

FLOW = 'endArrow=open;endSize=8;'
SIDES = {'L': (0, 0.5), 'R': (1, 0.5), 'T': (0.5, 0), 'B': (0.5, 1)}


class Act:
    """Nodes are first described (row, column), then placed in one go: each row's height
    depends on its tallest node, with a constant gap between rows."""
    H = {'init': 20, 'final': 24, 'ffinal': 24, 'dec': 26, 'bar': 6}

    def __init__(self, name, lanes, cols, gap=30, y0=20, head=30, first=24):
        self.d = Diagram(name)
        self.lanes = []
        x = 40
        for t, w in lanes:
            lid = self.d.lane(t, x, y0, w, 200)
            self.lanes.append([x, w, lid])
            x += w
        self.cols = cols
        self.gap = gap
        self.y0 = y0
        self.top = y0 + head + first
        self.n = {}
        self.specs = []
        self.yc = None

    # ------------------------------------------------------------ node description
    def lane_of(self, x):
        for lx, w, lid in self.lanes:
            if lx <= x < lx + w:
                return lid
        return '1'

    def X(self, c):
        return self.cols[c] if isinstance(c, str) else c

    def start(self, k, c, r):
        self.specs.append(('init', k, c, r, None))

    def end(self, k, c, r):
        self.specs.append(('final', k, c, r, None))

    def fend(self, k, c, r):
        self.specs.append(('ffinal', k, c, r, None))

    def act(self, k, text, c, r, w=None):
        lines = text.split('\n')
        w = w or max(150, up(max(tw(l) for l in lines) + 30))
        h = up(len(lines) * LH + 14, 2)
        self.specs.append(('act', k, c, r, (text, w, h)))

    def dec(self, k, c, r):
        self.specs.append(('dec', k, c, r, None))

    def bar(self, k, c, r, w=140):
        self.specs.append(('bar', k, c, r, w))

    # ------------------------------------------------------------ layout
    def _h(self, sp):
        return sp[4][2] if sp[0] == 'act' else self.H[sp[0]]

    def layout(self):
        if self.yc is not None:
            return
        rows = {}
        for sp in self.specs:
            rows[sp[3]] = max(rows.get(sp[3], 0), self._h(sp))
        self.yc = {}
        y = None
        prev = None
        for r in sorted(rows):
            if y is None:
                y = self.top + rows[r] / 2
            else:
                y += rows[prev] / 2 + self.gap + rows[r] / 2 + 50 * (r - prev - 1)
            self.yc[r] = y
            prev = r
        for kind, k, c, r, extra in self.specs:
            x, yy = self.X(c), self.yc[r]
            par = self.lane_of(x)
            if kind == 'init':
                self.n[k] = self.d.initial(x, yy, parent=par)
            elif kind == 'final':
                self.n[k] = self.d.final(x, yy, parent=par)
            elif kind == 'ffinal':
                self.n[k] = self.d.flowfinal(x, yy, parent=par)
            elif kind == 'dec':
                self.n[k] = self.d.choice(x, yy, parent=par, size=26)
            elif kind == 'bar':
                self.n[k] = self.d.bar(x, yy, w=extra, parent=par)
            else:
                text, w, h = extra
                self.n[k] = self.d.action(text, x, yy - h / 2, w, h, parent=par)

    def Y(self, r):
        self.layout()
        return self.yc[r]

    # ------------------------------------------------------------ flows
    def _pt(self, k, side):
        return self.d.pt(self.n[k], side)

    def flow(self, a, b, g=None, ex=None, en=None, via=None, gside=None, galong=4):
        """Flow from a to b. By default: vertical if same column, otherwise Z-shaped.
        ex / en: exit / entry side ('T', 'B', 'L', 'R') for an L-shaped or horizontal route."""
        self.layout()
        A, B = self.n[a], self.n[b]
        ax = self.d.cx(A)
        bx = self.d.cx(B)
        if ex is None and en is None:
            ex, en = 'B', 'T'
            if abs(ax - bx) >= 1 and via is None:
                via = (self.d.bottom(A) + self.d.abs[B][1]) / 2
        ex = ex or 'B'
        en = en or 'T'
        straight = (ex in 'TB' and en in 'TB' and abs(ax - bx) < 1) or \
                   (ex in 'LR' and en in 'LR' and abs(self.d.cy(A) - self.d.cy(B)) < 1)
        if straight:
            e = self.d.edge(A, B, FLOW, exit=ex, entry=en)
        else:
            e = self.d.edge(A, B, FLOW, exit=ex, entry=en, route='orth', via=via)
        if g:
            side = gside or ('b' if ex in 'TB' else 'a')
            self.d.end_label(e, 's', g, side=side, along=galong)
        return e

    def back(self, a, b, x, g=None, ex=None, en=None, gside='a'):
        """Back flow (upwards) through a vertical corridor at x."""
        self.layout()
        A, B = self.n[a], self.n[b]
        ex = ex or ('L' if x < self.d.cx(A) else 'R')
        en = en or ('L' if x < self.d.cx(B) else 'R')
        S = self._pt(a, ex)
        T = self._pt(b, en)
        e = self.d.edge(A, B, FLOW, exit=ex, entry=en, route='poly', pts=[(x, S[1]), (x, T[1])])
        if g:
            self.d.end_label(e, 's', g, side=gside)
        return e

    def path(self, a, b, pts, ex, en, g=None, gside='a'):
        """Flow with a forced route (explicit waypoints)."""
        self.layout()
        e = self.d.edge(self.n[a], self.n[b], FLOW, exit=ex, entry=en, route='poly', pts=pts)
        if g:
            self.d.end_label(e, 's', g, side=gside)
        return e

    def finish(self, pad=30):
        self.layout()
        bottom = max(self.d.bottom(i) for i in self.n.values()) + pad
        for lx, w, lid in self.lanes:
            h = bottom - self.y0
            x, y, ww, hh = self.d.abs[lid]
            self.d.abs[lid] = (x, y, ww, h)
            self.d.cell(lid)['h'] = h
            self.d.ext[lid] = (x, y, x + ww, y + h)
        return self.d
