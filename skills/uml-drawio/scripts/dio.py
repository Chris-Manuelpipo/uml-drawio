"""UML diagram generator for draw.io.

Diagrams are described in Python with explicit coordinates on a 10 px grid. Each
edge route is computed in advance (it reproduces draw.io's own routing), so that
multiplicities and association names can be placed precisely, and overlaps and
crossings can be checked automatically (Diagram.lint).

WARNING: once a generated .drawio file has been edited by hand in draw.io, the file
is the source of truth. Re-running the generator overwrites manual edits.
"""
import html
import math
import os
import sys
from xml.sax.saxutils import quoteattr

from PIL import ImageFont

# ---------------------------------------------------------------- metrics
_FONT_DIRS = [
    '/usr/share/fonts/truetype/liberation', '/usr/share/fonts/liberation-sans', '/usr/share/fonts/liberation',
    '/usr/share/fonts/TTF', '/Library/Fonts', '/System/Library/Fonts/Supplemental',
    os.path.expanduser('~/Library/Fonts'), os.path.expanduser('~/.local/share/fonts'),
    os.path.join(os.environ.get('WINDIR', 'C:/Windows'), 'Fonts')]
# Helvetica-metric fonts (draw.io renders Helvetica, which falls back to Arial / Liberation Sans)
_FONT_FILES = {
    (0, 0): ['LiberationSans-Regular.ttf', 'Arial.ttf', 'arial.ttf', 'Helvetica.ttc'],
    (1, 0): ['LiberationSans-Bold.ttf', 'Arial Bold.ttf', 'arialbd.ttf', 'Helvetica.ttc'],
    (0, 1): ['LiberationSans-Italic.ttf', 'Arial Italic.ttf', 'ariali.ttf', 'Helvetica.ttc'],
    (1, 1): ['LiberationSans-BoldItalic.ttf', 'Arial Bold Italic.ttf', 'arialbi.ttf', 'Helvetica.ttc']}
_F = {}


def _find_font(names):
    env = os.environ.get('UML_DRAWIO_FONT_DIR')
    for d in ([env] if env else []) + _FONT_DIRS:
        for n in names:
            p = os.path.join(d, n)
            if os.path.isfile(p):
                return p
    return None


def font(size=12, bold=False, italic=False):
    k = (size, bold, italic)
    if k not in _F:
        p = _find_font(_FONT_FILES[(int(bold), int(italic))])
        if p is None:
            sys.stderr.write('uml-drawio: Liberation Sans / Arial not found, text widths are approximate '
                             '(install fonts-liberation or set UML_DRAWIO_FONT_DIR)\n')
            _F[k] = ImageFont.load_default(size=size)
        else:
            _F[k] = ImageFont.truetype(p, size)
    return _F[k]


def tw(s, size=12, bold=False, italic=False):
    """Text width in px (longest line)."""
    f = font(size, bold, italic)
    return max((f.getlength(l) for l in s.split('\n')), default=0)


LH = 14.4     # draw.io line height at 12 px
LH11 = 13.2   # at 11 px
ACTOR_BOX_PAD = 6  # padding of the frame around an actor lifeline name (profile gi)


def nl(s):
    return len(s.split('\n'))


def esc(s):
    """Text -> draw.io HTML: escaping, line breaks, leading spaces kept."""
    out = []
    for line in s.split('\n'):
        n = len(line) - len(line.lstrip(' '))
        out.append('&nbsp;' * n + html.escape(line.lstrip(' '), quote=False))
    return '<br>'.join(out)


def up(v, g=10):
    return int(math.ceil(v / g - 1e-9)) * g


# ---------------------------------------------------------------- styles
V = 'html=1;strokeColor=#000000;fillColor=#FFFFFF;fontColor=#000000;'
E = 'html=1;rounded=0;strokeColor=#000000;fontColor=#000000;fontSize=11;endSize=10;'
LBL = 'edgeLabel;html=1;resizable=0;labelBackgroundColor=none;fontSize=11;fontColor=#000000;'

ASSOC = 'endArrow=none;'
NAV = 'endArrow=open;'
GEN = 'endArrow=block;endFill=0;endSize=14;'
REAL = 'endArrow=block;endFill=0;endSize=14;dashed=1;'
DEP = 'endArrow=open;dashed=1;'
COMP = 'startArrow=diamondThin;startFill=1;startSize=16;endArrow=none;'
COMPNAV = 'startArrow=diamondThin;startFill=1;startSize=16;endArrow=open;'
AGREG = 'startArrow=diamondThin;startFill=0;startSize=16;endArrow=none;'
FLOW = 'endArrow=open;'
NOTELINK = 'endArrow=none;dashed=1;'

SIDES = {'L': (0, 0.5), 'R': (1, 0.5), 'T': (0.5, 0), 'B': (0.5, 1)}

DIAGRAMS = {}


def diagram(fn):
    """Decorator: registers a function d_<name>() that returns a Diagram."""
    DIAGRAMS[fn.__name__.replace('d_', '', 1)] = fn
    return fn


class Diagram:
    def __init__(self, name, heading='', frame=False):
        self.name = name
        self.heading = heading
        self.frame = frame
        self.cells = []
        self.abs = {}
        self.ext = {}
        self.kind = {}
        self.parent = {}
        self.routes = {}
        self.ends = {}
        self.n = 0
        self.extra_ext = []

    # ------------------------------------------------------------ low level
    def _id(self, p='c'):
        self.n += 1
        return f'{p}{self.n}'

    def vertex(self, value, style, x, y, w, h, parent='1', id=None, ext=None, kind='box', connectable=True):
        id = id or self._id()
        self.cells.append(dict(t='v', id=id, value=value, style=style, x=x, y=y, w=w, h=h,
                               parent=parent, connectable=connectable))
        self.abs[id] = (x, y, w, h)
        self.ext[id] = ext or (x, y, x + w, y + h)
        self.kind[id] = kind
        self.parent[id] = parent
        return id

    def cell(self, id):
        return next(c for c in self.cells if c['id'] == id)

    def descendants(self, id):
        out, todo = [], [id]
        while todo:
            p = todo.pop()
            kids = [k for k, v in self.parent.items() if v == p]
            out += kids
            todo += kids
        return out

    def move(self, id, x, y):
        """Move a shape (and its children) so that its top-left corner is at (x, y)."""
        ox, oy, w, h = self.abs[id]
        dx, dy = x - ox, y - oy
        for cid in [id] + self.descendants(id):
            ax, ay, aw, ah = self.abs[cid]
            self.abs[cid] = (ax + dx, ay + dy, aw, ah)
            c = self.cell(cid)
            c['x'] += dx
            c['y'] += dy
            e = self.ext[cid]
            self.ext[cid] = (e[0] + dx, e[1] + dy, e[2] + dx, e[3] + dy)
        return id

    def size(self, id):
        return self.abs[id][2], self.abs[id][3]

    def right(self, id):
        x, y, w, h = self.abs[id]
        return x + w

    def bottom(self, id):
        x, y, w, h = self.abs[id]
        return y + h

    def pt(self, id, f):
        x, y, w, h = self.abs[id]
        if isinstance(f, str):
            f = SIDES[f]
        return (x + f[0] * w, y + f[1] * h)

    def side(self, id, side, v=None):
        """Fraction (exitX, exitY) of the point on side ('T','B','L','R') at coordinate v."""
        x, y, w, h = self.abs[id]
        if side in 'TB':
            fx = 0.5 if v is None else round((v - x) / w, 4)
            return (fx, 0 if side == 'T' else 1)
        fy = 0.5 if v is None else round((v - y) / h, 4)
        return (0 if side == 'L' else 1, fy)

    def cx(self, id):
        x, y, w, h = self.abs[id]
        return x + w / 2

    def cy(self, id):
        x, y, w, h = self.abs[id]
        return y + h / 2

    @staticmethod
    def _side(f):
        if isinstance(f, str):
            return f
        fx, fy = f
        if fy == 0:
            return 'T'
        if fy == 1:
            return 'B'
        if fx == 0:
            return 'L'
        if fx == 1:
            return 'R'
        return None

    def _center(self, id):
        x, y, w, h = self.abs[id]
        return (x + w / 2, y + h / 2)

    def _clip(self, id, outer):
        """Point on the perimeter of id in the direction of outer (floating edge)."""
        x, y, w, h = self.abs[id]
        cx, cy = x + w / 2, y + h / 2
        dx, dy = outer[0] - cx, outer[1] - cy
        if dx == 0 and dy == 0:
            return (cx, cy)
        if self.kind[id] == 'ellipse':
            a, b = w / 2, h / 2
            t = 1 / math.sqrt((dx / a) ** 2 + (dy / b) ** 2)
        else:
            tx = (w / 2) / abs(dx) if dx else 1e9
            ty = (h / 2) / abs(dy) if dy else 1e9
            t = min(tx, ty)
        return (cx + dx * t, cy + dy * t)

    # ------------------------------------------------------------ edges
    def edge(self, s, t, style='', value='', exit=None, entry=None, route='straight', via=None,
             pts=None, lpos=0.5, loff=(0, 0), lstyle='', id=None, sp=None, tp=None,
             sp_override=None, tp_override=None):
        """route: 'straight' (one segment), 'orth' (draw.io orthogonal: L or Z shape; via = position of
        the middle segment), 'poly' (straight segments through the points pts)."""
        id = id or self._id('e')
        st = E + style
        S = sp if sp else (self.pt(s, exit) if exit is not None else None)
        T = tp if tp else (self.pt(t, entry) if entry is not None else None)
        if sp_override:
            S = sp_override
        if tp_override:
            T = tp_override
        if exit is not None and not sp:
            f = SIDES[exit] if isinstance(exit, str) else exit
            st += f'exitX={f[0]};exitY={f[1]};exitDx=0;exitDy=0;'
        if entry is not None and not tp:
            f = SIDES[entry] if isinstance(entry, str) else entry
            st += f'entryX={f[0]};entryY={f[1]};entryDx=0;entryDy=0;'
        points = []
        if route == 'straight':
            if S is None:
                S = self._clip(s, T if T else self._center(t))
            if T is None:
                T = self._clip(t, S)
            path = [S, T]
        elif route == 'orth':
            st += 'edgeStyle=orthogonalEdgeStyle;'
            ds, dt = self._side(exit), self._side(entry)
            vs, vt = ds in 'TB', dt in 'TB'
            if vs and vt:
                if abs(S[0] - T[0]) < 0.5:
                    path = [S, T]
                else:
                    ym = via if via is not None else (S[1] + T[1]) / 2
                    path = [S, (S[0], ym), (T[0], ym), T]
                    if via is not None:
                        points = [(S[0], ym)]   # draw.io: a waypoint is a corner
            elif not vs and not vt:
                if abs(S[1] - T[1]) < 0.5:
                    path = [S, T]
                else:
                    xm = via if via is not None else (S[0] + T[0]) / 2
                    path = [S, (xm, S[1]), (xm, T[1]), T]
                    if via is not None:
                        points = [(xm, S[1])]
            elif vs and not vt:
                path = [S, (S[0], T[1]), T]
            else:
                path = [S, (T[0], S[1]), T]
        elif route == 'poly':
            st += 'edgeStyle=none;'
            points = list(pts)
            if S is None:
                S = self._clip(s, points[0])
            if T is None:
                T = self._clip(t, points[-1])
            path = [S] + points + [T]
        else:
            raise ValueError(route)
        st += lstyle
        geo = dict(points=points, lpos=lpos, loff=loff, path=path, sp=sp, tp=tp)
        self.cells.append(dict(t='e', id=id, value=value, style=st, s=s, tt=t, geo=geo))
        self.routes[id] = path
        self.ends[id] = (s, t)
        if value:
            px, py = self.point_at(path, lpos)
            txt = html.unescape(value.replace('<br>', '\n'))
            w = tw(txt, 11) + 8
            h = nl(txt) * LH11 + 4
            self.extra_ext.append((px + loff[0] - w / 2, py + loff[1] - h, px + loff[0] + w / 2, py + loff[1] + h))
        return id

    @staticmethod
    def point_at(path, frac):
        segs = [math.dist(path[i], path[i + 1]) for i in range(len(path) - 1)]
        L = sum(segs)
        d = frac * L
        for i, sl in enumerate(segs):
            if d <= sl or i == len(segs) - 1:
                f = 0 if sl == 0 else min(1, d / sl)
                a, b = path[i], path[i + 1]
                return (a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f)
            d -= sl

    @staticmethod
    def frac_of_point(path, P):
        segs = [math.dist(path[i], path[i + 1]) for i in range(len(path) - 1)]
        L = sum(segs)
        acc = 0
        for i, sl in enumerate(segs):
            a, b = path[i], path[i + 1]
            if abs(math.dist(a, P) + math.dist(P, b) - sl) < 0.5:
                return (acc + math.dist(a, P)) / L
            acc += sl
        return 0.5

    def end_label(self, eid, end, text, side='a', gap=4, along=4):
        """Label near an edge end (multiplicity, role). side 'a' = above / left,
        'b' = below / right."""
        path = self.routes[eid]
        if end == 's':
            P, Q = path[0], path[1]
            rel = -1
        else:
            P, Q = path[-1], path[-2]
            rel = 1
        dx, dy = Q[0] - P[0], Q[1] - P[1]
        if abs(dx) >= abs(dy):
            right = dx > 0
            ax = P[0] + (along if right else -along)
            align = 'left' if right else 'right'
            if side == 'a':
                ay, valign = P[1] - 1, 'bottom'
            else:
                ay, valign = P[1] + 1, 'top'
        else:
            down = dy > 0
            ay = P[1] + (along if down else -along)
            valign = 'top' if down else 'bottom'
            if side == 'b':
                ax, align = P[0] + gap, 'left'
            else:
                ax, align = P[0] - gap, 'right'
        lid = self._id('l')
        st = LBL + f'align={align};verticalAlign={valign};'
        self.cells.append(dict(t='l', id=lid, value=esc(text), style=st, parent=eid, rel=rel,
                               off=(ax - P[0], ay - P[1])))
        w, h = tw(text, 11), nl(text) * LH11
        x0 = ax if align == 'left' else ax - w
        y0 = ay if valign == 'top' else ay - h
        self.extra_ext.append((x0, y0, x0 + w, y0 + h))
        return lid

    def aname(self, eid, text, seg=None, side='a', dist=4, at=0.5):
        """Edge label (association name, guard, keyword) at the middle of a segment."""
        c = self.cell(eid)
        path = self.routes[eid]
        if seg is None:
            seg = max(range(len(path) - 1), key=lambda i: math.dist(path[i], path[i + 1]))
        a, b = path[seg], path[seg + 1]
        mid = (a[0] + (b[0] - a[0]) * at, a[1] + (b[1] - a[1]) * at)
        frac = self.frac_of_point(path, mid)
        w, h = tw(text, 11), nl(text) * LH11
        if abs(b[0] - a[0]) >= abs(b[1] - a[1]):
            if side == 'a':
                st, off, box = 'verticalAlign=bottom;', (0, -dist), (mid[0] - w / 2, mid[1] - dist - h, mid[0] + w / 2, mid[1])
            else:
                st, off, box = 'verticalAlign=top;', (0, dist), (mid[0] - w / 2, mid[1], mid[0] + w / 2, mid[1] + dist + h)
        else:
            if side == 'a':
                st, off, box = 'align=right;', (-dist - 2, 0), (mid[0] - dist - 2 - w, mid[1] - h / 2, mid[0], mid[1] + h / 2)
            else:
                st, off, box = 'align=left;', (dist + 2, 0), (mid[0], mid[1] - h / 2, mid[0] + dist + 2 + w, mid[1] + h / 2)
        c['value'] = esc(text)
        c['style'] += st + 'labelBackgroundColor=none;'
        c['geo']['lpos'] = frac
        c['geo']['loff'] = off
        self.extra_ext.append(box)

    # ------------------------------------------------------------ general shapes
    def text(self, value, x, y, w=None, h=None, style='', size=12, bold=False, align='left'):
        lines = value.split('\n')
        w = w or up(tw(value, size, bold) + 10, 2)
        h = h or up(len(lines) * (LH if size == 12 else LH11) + 6, 2)
        st = (f'text;html=1;strokeColor=none;fillColor=none;align={align};verticalAlign=middle;'
              f'whiteSpace=nowrap;fontSize={size};fontColor=#000000;spacing=2;' + ('fontStyle=1;' if bold else '') + style)
        return self.vertex(esc(value), st, x, y, w, h, kind='text')

    def box(self, label_html, x, y, w, h, style='', id=None, kind='box', parent='1'):
        return self.vertex(label_html, 'rounded=0;whiteSpace=wrap;' + V + style, x, y, w, h, id=id, kind=kind,
                           parent=parent)

    def note(self, text, x, y, w=None, h=None, id=None, parent='1'):
        w = w or up(tw(text) + 30)
        h = h or up(nl(text) * LH + 14)
        st = 'shape=note;whiteSpace=wrap;size=12;align=left;verticalAlign=top;spacingLeft=8;spacingTop=4;spacingRight=8;' + V
        return self.vertex(esc(text), st, x, y, w, h, id=id, kind='note', parent=parent)

    # ------------------------------------------------------------ use cases, context
    def actor(self, label, x, y, label_top=False, id=None, system=False):
        """UML actor (stick figure 30 x 60).
        system=False: human actor.
        system=True or 'bar': system actor, head crossed by a horizontal bar (GI profile default).
        system='keyword': system actor shown as a stick figure with the keyword «system» under it."""
        if system == 'keyword':
            label = '«system»\n' + label
        w = tw(label)
        h = nl(label) * LH
        if label_top:
            st = 'shape=umlActor;verticalLabelPosition=top;verticalAlign=bottom;outlineConnect=0;' + V
            ext = (x + 15 - w / 2, y - h - 2, x + 15 + w / 2, y + 60)
        else:
            st = 'shape=umlActor;verticalLabelPosition=bottom;verticalAlign=top;outlineConnect=0;' + V
            ext = (x + 15 - w / 2, y, x + 15 + w / 2, y + 60 + h + 2)
        aid = self.vertex(esc(label), st, x, y, 30, 60, id=id, ext=ext, kind='actor')
        if system in (True, 'bar'):
            self.head_bar(aid, x + 15, y + 7.5)
        return aid

    def head_bar(self, parent, cx, cy, r=7.5):
        """System actor: horizontal bar crossing the head (circle of centre (cx, cy), radius r)
        from edge to edge through its middle. Child of the shape: it follows it when moved."""
        st = 'line;strokeWidth=1;fillColor=none;strokeColor=#000000;html=1;movable=0;resizable=0;' \
             'rotatable=0;deletable=1;editable=0;connectable=0;'
        return self.vertex('', st, cx - r, cy - 1, 2 * r, 2, parent=parent, kind='child', connectable=False)

    def sys_actor(self, label, x, y, w=None, h=50, id=None):
        w = w or up(max(tw(label, bold=True), tw('«actor»')) + 30)
        v = '«actor»<br><b>' + esc(label) + '</b>'
        return self.vertex(v, 'rounded=0;whiteSpace=wrap;' + V, x, y, w, h, id=id)

    def usecase(self, label, cx, cy, w=200, h=60, ext=None, id=None):
        if ext:
            v = (esc(label) + '<hr style="border:none;border-top:1px solid #000;margin:4px 6px;">'
                 + '<font style="font-size:11px">' + esc(ext) + '</font>')
        else:
            v = esc(label)
        return self.vertex(v, 'ellipse;whiteSpace=wrap;spacingLeft=14;spacingRight=14;' + V,
                           cx - w / 2, cy - h / 2, w, h, id=id, kind='ellipse')

    def boundary(self, label, x, y, w, h):
        return self.vertex(esc(label), 'rounded=0;whiteSpace=wrap;verticalAlign=top;fontStyle=1;spacingTop=4;'
                           + V.replace('fillColor=#FFFFFF', 'fillColor=none'), x, y, w, h, kind='container')

    # ------------------------------------------------------------ classes, objects, packages
    def klass(self, name, x, y, attrs=None, ops=None, stereo=None, abstract=False, w=None, min_w=0,
              name_style='', id=None, parent='1', obj=False, kind='box', min_h=0):
        """Native draw.io UML class (header + editable compartments).
        attrs=None with ops: operations compartment only (interfaces)."""
        ops_only = attrs is None and ops is not None
        attrs = attrs or []
        bold = not obj
        widths = [tw(name, bold=bold, italic=abstract)] + [tw(a) for a in attrs] + [tw(o) for o in (ops or [])]
        if stereo:
            widths.append(tw('«' + stereo + '»'))
        w = w or max(min_w, up(max(widths) + 26))
        head = 40 if stereo else 26
        if stereo:
            nm = ('<i>' + esc(name) + '</i>') if abstract else esc(name)
            hv = '«' + esc(stereo) + '»<br><b>' + nm + '</b>'
            fs = 0
        else:
            hv = esc(name)
            fs = 4 if obj else (3 if abstract else 1)
        if not attrs and ops is None:
            st = 'rounded=0;whiteSpace=wrap;' + V + f'fontStyle={fs};' + name_style
            return self.vertex(hv, st, x, y, w, head if stereo else 30, id=id, parent=parent, kind=kind)
        ha = up(len(attrs) * LH + 10, 2) if attrs else 10
        ho = up(len(ops) * LH + 10, 2) if ops else 0
        if ops_only:
            ha = 0
        H = head + ha + ((8 + ho) if ops is not None else 0) - (8 if ops_only else 0)
        if min_h > H and ops is not None:
            ho += min_h - H
            H = min_h
        st = ('swimlane;fontStyle=%d;align=center;verticalAlign=middle;childLayout=stackLayout;horizontal=1;'
              'startSize=%d;horizontalStack=0;resizeParent=1;resizeParentMax=0;resizeLast=0;collapsible=0;'
              'marginBottom=0;whiteSpace=wrap;swimlaneFillColor=#FFFFFF;' % (fs, head)) + V + name_style
        cid = self.vertex(hv, st, x, y, w, H, id=id, parent=parent, kind=kind)
        tst = ('text;strokeColor=none;fillColor=none;align=left;verticalAlign=top;spacingLeft=6;spacingRight=6;'
               'spacingTop=2;overflow=hidden;rotatable=0;points=[[0,0.5],[1,0.5]];portConstraint=eastwest;'
               'whiteSpace=nowrap;html=1;fontColor=#000000;')
        if ops_only:
            self.vertex('<br>'.join(esc(o) for o in ops), tst, x, y + head, w, ho, parent=cid, kind='child')
            return cid
        self.vertex('<br>'.join(esc(a) for a in attrs), tst, x, y + head, w, ha, parent=cid, kind='child')
        if ops is not None:
            self.vertex('', 'line;strokeWidth=1;fillColor=none;align=left;verticalAlign=middle;spacingTop=-1;'
                        'spacingLeft=3;spacingRight=3;rotatable=0;labelPosition=right;points=[];'
                        'portConstraint=eastwest;strokeColor=#000000;', x, y + head + ha, w, 8, parent=cid,
                        kind='child')
            self.vertex('<br>'.join(esc(o) for o in ops), tst, x, y + head + ha + 8, w, ho, parent=cid,
                        kind='child')
        return cid

    def package(self, name, x, y, w, h, leaf=False, id=None, parent='1'):
        if leaf:
            st = 'shape=folder;tabWidth=36;tabHeight=12;tabPosition=left;fontStyle=1;whiteSpace=wrap;spacingTop=12;' + V
            return self.vertex(esc(name), st, x, y, w, h, id=id, parent=parent, kind='box')
        tab = up(tw(name, bold=True) + 20)
        st = (f'shape=folder;tabWidth={tab};tabHeight=22;tabPosition=left;fontStyle=1;whiteSpace=wrap;'
              'verticalAlign=top;align=left;spacingLeft=8;spacingTop=1;container=1;collapsible=0;') + \
            V.replace('fillColor=#FFFFFF', 'fillColor=none')
        return self.vertex(esc(name), st, x, y, w, h, id=id, parent=parent, kind='container')

    # ------------------------------------------------------------ states, activities
    def state(self, name, x, y, w=None, internal=None, h=None, parent='1', id=None):
        lines = internal.split('\n') if internal else []
        w = w or up(max([tw(name)] + [tw(l) for l in lines]) + 30)
        if not internal:
            return self.vertex(esc(name), 'rounded=1;arcSize=30;whiteSpace=wrap;' + V, x, y, w, h or 40,
                               parent=parent, id=id)
        hc = up(len(lines) * LH + 10, 2)
        st = ('swimlane;rounded=1;arcSize=16;fontStyle=0;startSize=26;horizontal=1;collapsible=0;'
              'swimlaneFillColor=#FFFFFF;childLayout=stackLayout;resizeParent=1;resizeLast=1;'
              'horizontalStack=0;marginBottom=0;whiteSpace=wrap;') + V
        sid = self.vertex(esc(name), st, x, y, w, 26 + hc, parent=parent, id=id)
        self.vertex(esc(internal), 'text;strokeColor=none;fillColor=none;align=left;verticalAlign=top;'
                    'spacingLeft=8;spacingTop=2;whiteSpace=nowrap;html=1;fontColor=#000000;',
                    x, y + 26, w, hc, parent=sid, kind='child')
        return sid

    def composite(self, name, x, y, w, h, parent='1'):
        st = ('swimlane;rounded=1;arcSize=4;fontStyle=0;startSize=26;horizontal=1;collapsible=0;container=1;'
              'swimlaneFillColor=none;whiteSpace=wrap;') + V
        return self.vertex(esc(name), st, x, y, w, h, parent=parent, kind='container')

    def initial(self, cx, cy, parent='1'):
        return self.vertex('', 'ellipse;fillColor=#000000;strokeColor=#000000;html=1;', cx - 10, cy - 10, 20, 20,
                           parent=parent, kind='small')

    def final(self, cx, cy, parent='1'):
        return self.vertex('', 'ellipse;shape=endState;fillColor=#000000;strokeColor=#000000;html=1;',
                           cx - 12, cy - 12, 24, 24, parent=parent, kind='small')

    def flowfinal(self, cx, cy, parent='1'):
        return self.vertex('', 'shape=sumEllipse;perimeter=ellipsePerimeter;html=1;' + V,
                           cx - 12, cy - 12, 24, 24, parent=parent, kind='small')

    def choice(self, cx, cy, parent='1', size=24, label=None, lpos='right'):
        st = 'rhombus;' + V
        ext = None
        if label:
            w = tw(label, 11)
            hh = nl(label) * LH11
            if lpos == 'right':
                st += 'labelPosition=right;verticalLabelPosition=middle;align=left;verticalAlign=middle;spacingLeft=4;fontSize=11;'
                ext = (cx - size / 2, cy - hh / 2, cx + size / 2 + 6 + w, cy + hh / 2)
            elif lpos == 'left':
                st += 'labelPosition=left;verticalLabelPosition=middle;align=right;verticalAlign=middle;spacingRight=4;fontSize=11;'
                ext = (cx - size / 2 - 6 - w, cy - hh / 2, cx + size / 2, cy + hh / 2)
            else:
                st += 'labelPosition=center;verticalLabelPosition=top;align=center;verticalAlign=bottom;fontSize=11;'
                ext = (cx - w / 2, cy - size / 2 - hh - 2, cx + w / 2, cy + size / 2)
        return self.vertex(esc(label or ''), st, cx - size / 2, cy - size / 2, size, size, parent=parent,
                           kind='small', ext=ext)

    def bar(self, cx, cy, w=120, horizontal=True, parent='1'):
        """Fork / join bar."""
        st = 'rounded=0;fillColor=#000000;strokeColor=#000000;html=1;'
        if horizontal:
            return self.vertex('', st, cx - w / 2, cy - 3, w, 6, parent=parent, kind='small')
        return self.vertex('', st, cx - 3, cy - w / 2, 6, w, parent=parent, kind='small')

    def action(self, text, cx, y, w=None, h=None, parent='1'):
        w = w or up(tw(text) + 30)
        h = h or up(nl(text) * LH + 18)
        return self.vertex(esc(text), 'rounded=1;arcSize=24;whiteSpace=wrap;' + V, cx - w / 2, y, w, h,
                           parent=parent)

    def lane(self, name, x, y, w, h):
        st = 'swimlane;startSize=30;horizontal=1;collapsible=0;container=1;fontStyle=1;swimlaneFillColor=none;whiteSpace=wrap;' + V
        return self.vertex(esc(name), st, x, y, w, h, kind='container')

    # ------------------------------------------------------------ components, deployment
    def component(self, name, x, y, w=None, h=60, parent='1', container=False):
        w = w or up(max(tw(name.split('\n')[0], bold=True), tw('«component»')) + 60)
        v = '«component»<br><b>' + esc(name) + '</b>'
        st = 'rounded=0;whiteSpace=wrap;' + V
        if container:
            st += 'verticalAlign=top;spacingTop=4;container=1;collapsible=0;'
        cid = self.vertex(v, st, x, y, w, h, parent=parent, kind='container' if container else 'box')
        self.vertex('', 'shape=module;jettyWidth=6;jettyHeight=4;' + V, x + w - 24, y + 6, 14, 18, parent=cid,
                    kind='child')
        return cid

    def iface(self, name, cx, cy, lpos='top'):
        st = 'ellipse;html=1;fontSize=11;' + V
        w = tw(name, 11)
        if lpos == 'top':
            st += 'labelPosition=center;verticalLabelPosition=top;align=center;verticalAlign=bottom;'
            ext = (cx - w / 2, cy - 26, cx + w / 2, cy + 10)
        elif lpos == 'bottom':
            st += 'labelPosition=center;verticalLabelPosition=bottom;align=center;verticalAlign=top;'
            ext = (cx - w / 2, cy - 10, cx + w / 2, cy + 26)
        elif lpos == 'right':
            st += 'labelPosition=right;verticalLabelPosition=middle;align=left;verticalAlign=middle;spacingLeft=2;'
            ext = (cx - 10, cy - 8, cx + 14 + w, cy + 8)
        elif lpos == 'topleft':
            st += 'labelPosition=left;verticalLabelPosition=top;align=right;verticalAlign=bottom;'
            ext = (cx - 10 - w, cy - 26, cx + 10, cy + 10)
        else:
            st += 'labelPosition=left;verticalLabelPosition=middle;align=right;verticalAlign=middle;spacingRight=2;'
            ext = (cx - 14 - w, cy - 8, cx + 10, cy + 8)
        return self.vertex(esc(name), st, cx - 10, cy - 10, 20, 20, kind='small', ext=ext)

    def node(self, name, x, y, w, h, stereo='device', parent='1'):
        v = ('«' + stereo + '»<br>' if stereo else '') + '<b>' + esc(name) + '</b>'
        # anchorPointDirection=0: without it draw.io rotates the connection points of the cube
        st = ('shape=cube;size=12;direction=south;anchorPointDirection=0;whiteSpace=wrap;verticalAlign=top;'
              'align=left;spacingLeft=8;spacingTop=12;container=1;collapsible=0;') + V
        return self.vertex(v, st, x, y, w, h, parent=parent, kind='container')

    def artifact(self, name, x, y, w=None, h=None, parent='1'):
        w = w or up(max(tw(name), tw('«artifact»')) + 30)
        h = h or up((nl(name) + 1) * LH + 12)
        return self.vertex('«artifact»<br>' + esc(name), 'rounded=0;whiteSpace=wrap;' + V, x, y, w, h, parent=parent)

    # ------------------------------------------------------------ UML frame (optional)
    def frame_box(self, heading_html, x, y, w, h):
        pw = up(tw(html.unescape(heading_html.replace('<b>', '').replace('</b>', ''))) + 34)
        st = (f'shape=umlFrame;whiteSpace=wrap;html=1;pointerEvents=0;width={pw};height=26;'
              'strokeColor=#000000;fillColor=#FFFFFF;fontColor=#000000;align=left;spacingLeft=8;')
        return self.vertex(heading_html, st, x, y, w, h, kind='frame')

    # ------------------------------------------------------------ checks
    def lint(self, margin=6):
        probs = []
        boxes = {i: self.abs[i] for i in self.abs
                 if self.kind[i] in ('box', 'actor', 'ellipse', 'note', 'text', 'small')}

        def anc(i):
            a = []
            while i in self.parent and self.parent[i] != '1':
                i = self.parent[i]
                a.append(i)
            return a
        ids = list(boxes)
        for i in range(len(ids)):
            for j in range(i + 1, len(ids)):
                a, b = ids[i], ids[j]
                if a in anc(b) or b in anc(a):
                    continue
                ax0, ay0, ax1, ay1 = self.ext[a]
                bx0, by0, bx1, by1 = self.ext[b]
                if ax0 < bx1 + margin and bx0 < ax1 + margin and ay0 < by1 + margin and by0 < ay1 + margin:
                    probs.append(f'overlap {a} / {b}')
        for eid, path in self.routes.items():
            s, t = self.ends[eid]
            skip = {s, t} | set(anc(s) if s else []) | set(anc(t) if t else [])
            for k in range(len(path) - 1):
                (x0, y0), (x1, y1) = path[k], path[k + 1]
                for bid, (bx, by, bw, bh) in boxes.items():
                    if bid in skip or (s and s in anc(bid)) or (t and t in anc(bid)):
                        continue
                    if _seg_hits_rect(x0, y0, x1, y1, bx + 1, by + 1, bw - 2, bh - 2):
                        probs.append(f'edge {eid} ({s}->{t}) crosses {bid}')
        return probs

    # ------------------------------------------------------------ export
    def bbox(self):
        xs0, ys0, xs1, ys1 = [], [], [], []
        for i, e in self.ext.items():
            if self.kind[i] == 'frame':
                continue
            xs0.append(e[0]); ys0.append(e[1]); xs1.append(e[2]); ys1.append(e[3])
        for p in self.routes.values():
            for x, y in p:
                xs0.append(x); xs1.append(x); ys0.append(y); ys1.append(y)
        for e in self.extra_ext:
            xs0.append(e[0]); ys0.append(e[1]); xs1.append(e[2]); ys1.append(e[3])
        return min(xs0), min(ys0), max(xs1), max(ys1)

    def to_xml(self):
        x0, y0, x1, y1 = self.bbox()
        cells = list(self.cells)
        if self.frame:
            ml, mt, mr, mb = 40, 56, 40, 36
        else:
            ml, mt, mr, mb = 20, 20, 20, 20
        fx, fy = math.floor((x0 - ml) / 10) * 10, math.floor((y0 - mt) / 10) * 10
        fw, fh = up(x1 + mr - fx), up(y1 + mb - fy)
        if self.frame:
            self.frame_box(self.heading, fx, fy, fw, fh)
            cells = [self.cells.pop()] + cells
        W, H = fw + 40, fh + 40
        sizes = [(827, 1169), (1169, 827), (1169, 1654), (1654, 1169), (2339, 1654)]
        pw, ph = next(((a, b) for a, b in sizes if W <= a and H <= b), (up(W, 100), up(H, 100)))
        dx = round((pw - fw) / 2 / 10) * 10 - fx
        dy = round((ph - fh) / 2 / 10) * 10 - fy
        out = []
        for c in cells:
            if c['t'] == 'v':
                if c['parent'] != '1':
                    px, py = self.abs[c['parent']][:2]
                else:
                    px, py = -dx, -dy
                x, y = c['x'] - px, c['y'] - py
                out.append('<mxCell id=%s value=%s style=%s vertex="1" parent=%s%s><mxGeometry x="%s" y="%s" '
                           'width="%s" height="%s" as="geometry"/></mxCell>' % (
                               quoteattr(c['id']), quoteattr(c['value']), quoteattr(c['style']),
                               quoteattr(c['parent']), '' if c['connectable'] else ' connectable="0"',
                               _n(x), _n(y), _n(c['w']), _n(c['h'])))
            elif c['t'] == 'e':
                g = c['geo']
                path = g['path']
                inner = ''
                if g['points']:
                    inner += '<Array as="points">' + ''.join(
                        '<mxPoint x="%s" y="%s"/>' % (_n(px + dx), _n(py + dy)) for px, py in g['points']) + '</Array>'
                if c['s'] is None or g['sp']:
                    inner += '<mxPoint x="%s" y="%s" as="sourcePoint"/>' % (_n(path[0][0] + dx), _n(path[0][1] + dy))
                if c['tt'] is None or g['tp']:
                    inner += '<mxPoint x="%s" y="%s" as="targetPoint"/>' % (_n(path[-1][0] + dx), _n(path[-1][1] + dy))
                off = ''
                if g['loff'] != (0, 0):
                    off = '<mxPoint x="%s" y="%s" as="offset"/>' % (_n(g['loff'][0]), _n(g['loff'][1]))
                st = ''
                if c['s']:
                    st += ' source=%s' % quoteattr(c['s'])
                if c['tt']:
                    st += ' target=%s' % quoteattr(c['tt'])
                out.append('<mxCell id=%s value=%s style=%s edge="1" parent="1"%s><mxGeometry x="%s" '
                           'relative="1" as="geometry">%s%s</mxGeometry></mxCell>' % (
                               quoteattr(c['id']), quoteattr(c['value']), quoteattr(c['style']), st,
                               _n(2 * g['lpos'] - 1), inner, off))
            elif c['t'] == 'l':
                out.append('<mxCell id=%s value=%s style=%s vertex="1" connectable="0" parent=%s><mxGeometry '
                           'x="%s" relative="1" as="geometry"><mxPoint x="%s" y="%s" as="offset"/></mxGeometry>'
                           '</mxCell>' % (quoteattr(c['id']), quoteattr(c['value']), quoteattr(c['style']),
                                          quoteattr(c['parent']), c['rel'], _n(c['off'][0]), _n(c['off'][1])))
        body = '\n        '.join(out)
        return ('<mxfile host="drawio" version="24.7.17">\n  <diagram id=%s name=%s>\n'
                '    <mxGraphModel dx="1200" dy="800" grid="1" gridSize="10" guides="1" tooltips="1" connect="1" '
                'arrows="1" fold="1" page="1" pageScale="1" pageWidth="%d" pageHeight="%d" math="0" shadow="0">\n'
                '      <root>\n        <mxCell id="0"/>\n        <mxCell id="1" parent="0"/>\n        %s\n'
                '      </root>\n    </mxGraphModel>\n  </diagram>\n</mxfile>\n') % (
                    quoteattr(self.name), quoteattr(self.name), pw, ph, body)


def _n(v):
    v = round(v, 2)
    return str(int(v)) if v == int(v) else str(v)


def _seg_hits_rect(x0, y0, x1, y1, rx, ry, rw, rh):
    dx, dy = x1 - x0, y1 - y0
    p = [-dx, dx, -dy, dy]
    q = [x0 - rx, rx + rw - x0, y0 - ry, ry + rh - y0]
    u0, u1 = 0.0, 1.0
    for pi, qi in zip(p, q):
        if pi == 0:
            if qi < 0:
                return False
        else:
            t = qi / pi
            if pi < 0:
                u0 = max(u0, t)
            else:
                u1 = min(u1, t)
            if u0 > u1:
                return False
    return True


# =====================================================================
# Sequence diagrams
# =====================================================================
SYNC = 'endArrow=block;endFill=1;endSize=8;'
REPLY = 'endArrow=open;endSize=8;dashed=1;'
CREATE = 'endArrow=open;endSize=8;dashed=1;'


class Seq:
    """Builds a sequence diagram: lifelines, messages, activations, fragments.
    Elements are recorded in chronological order, then created by finish()."""

    def __init__(self, d, top=80, first=150, step=34):
        self.d, self.top, self.y, self.step = d, top, first, step
        self.lls, self.order = {}, []
        self.acts, self.open = {}, {}
        self.items = []
        self.stack = []
        self.last = first
        self.minx = 1e9
        self.floor = 0           # lowest bar or loop drawn so far: fragments never cut through it
        self.tight = None        # (lifeline, y, n items): where a message sent back after an action goes
        self.opened_at = {}      # lifeline -> number of items when its last bar was opened

    def lifeline(self, key, name, cx, actor=False, w=None, system=False, underline=False, box=False):
        """box=True (actors only): name framed by a rectangle under the stick figure (profile gi)."""
        w = w or (30 if actor else max(110, up(tw(name) + 30)))
        self.lls[key] = dict(name=name, cx=cx, w=w, actor=actor, top=self.top - (40 if actor else 0),
                             created=False, system=system, underline=underline, box=box and actor)
        self.order.append(key)
        self.acts[key] = []
        self.open[key] = []
        self.minx = min(self.minx, cx - max(w, tw(name)) / 2)

    def activate(self, k):
        self.open[k].append(self.last - 6)
        self.opened_at[k] = len(self.items)

    def deactivate(self, k):
        y0 = self.open[k].pop()
        y1 = max(self.last + 8, y0 + 26)      # a bar is never a mere stub
        self.acts[k].append([y0, y1])
        self.floor = max(self.floor, y1)

    def _clear(self, off=16, margin=6):
        """Next level low enough for a fragment edge (at self.y - off) to pass under the floor."""
        self.tight = None
        self.y = max(self.y, self.floor + margin + off)

    def _adv(self, label):
        self.tight = None
        self.y += (nl(label) - 1) * LH11
        y = self.y
        self.last = y
        self.y += self.step
        return y

    def msg(self, a, b, label, kind=SYNC):
        t = self.tight
        if t and t[0] == a and t[2] == len(self.items) and self.lls[b]['cx'] < self.lls[a]['cx']:
            # first message sent back to the left right after an action: from the bottom of its bar
            y = t[1] + (nl(label) - 1) * LH11
            self.tight = None
            self.last = y
            self.y = y + self.step
        else:
            y = self._adv(label)
        self.items.append(('msg', a, b, label, kind, y))
        return y

    def reply(self, a, b, label=''):
        return self.msg(a, b, label, REPLY)

    def create(self, a, b, label='«create»'):
        y = self._adv(label)
        self.lls[b]['top'] = y - 20
        self.lls[b]['created'] = True
        self.items.append(('msg', a, b, label, CREATE, y))
        self.y += 18
        return y

    def selfmsg(self, a, label, h=None):
        """Action of an object on itself: the loop leaves at the top of an activation bar and comes
        back at its bottom.
        - right after the call that starts the processing: same level as that call, on the bar the
          call opened (or on a bar of its own if none was opened);
        - else on a bar of its own; nested (shifted right) if the lifeline is busy with other calls."""
        h = h or max(30, nl(label) * LH11 + 10)
        L = self.lls[a]
        prev = self.items[-1] if self.items else None
        incoming = prev is not None and (
            (prev[0] == 'msg' and prev[2] == a and 'dashed=1' not in prev[4] and prev[5] == self.last
             and self.lls[prev[1]]['cx'] < L['cx'])
            or (prev[0] == 'found' and prev[1] == a and prev[3] == self.last))
        fresh = bool(self.open[a]) and self.opened_at.get(a) == len(self.items)
        if incoming and (fresh or not self.open[a]):
            y1 = self.last
            mode = 'main' if fresh else 'own'
        else:
            y1 = self._adv(label)
            if fresh:                       # bar opened for this action: it starts with the loop
                self.open[a][-1] = y1 - 6
                mode = 'main'
            else:
                mode = 'nested' if self.open[a] else 'own'
        y2 = y1 + h
        if mode == 'own':
            self.acts[a].append([y1 - 6, y2 + 12])
        self.items.append(('self', a, label, y1, y2, mode))
        self.floor = max(self.floor, y2 + 12)
        self.last = y2 + 4
        self.y = max(self.y, y2 + self.step - 8)
        self.tight = (a, y2 + 6, len(self.items))
        return y1

    def found(self, b, label):
        y = self._adv(label)
        self.items.append(('found', b, label, y))
        return y

    def begin(self, op, guard, x0, x1, gx=None):
        self._clear()
        top = self.y - 16
        self.stack.append(dict(op=op, x0=x0, x1=x1, top=top, guards=[(top, guard, gx)], seps=[]))
        self.y += 32 + (nl(guard) - 1) * (LH11 + 4)

    def other(self, guard, gx=None):
        f = self.stack[-1]
        self._clear()
        sep = self.y - 16
        f['seps'].append(sep)
        f['guards'].append((sep, guard, gx))
        self.y += 32 + (nl(guard) - 1) * (LH11 + 4)

    def end(self):
        f = self.stack.pop()
        self._clear(off=14)
        f['bottom'] = self.y - 14
        self.items.append(('frag', f))
        self.last = f['bottom']
        self.y += 14

    def ref(self, text, x0, x1, h=40):
        self._clear()
        top = self.y - 16
        self.items.append(('ref', text, x0, x1, top, h))
        self.y = top + h + 16 + self.step - 10
        self.last = top + h

    def note(self, text, x, w=None):
        self._clear()
        top = self.y - 16
        h = up(nl(text) * LH + 14)
        self.items.append(('note', text, x, top, w, h))
        self.y = top + h + 16 + self.step - 10
        self.last = top + h

    def finish(self, bottom_pad=30):
        d = self.d
        bottom = self.y - self.step + bottom_pad
        ids = {}
        for k in self.order:
            L = self.lls[k]
            top = L['top']
            h = bottom - top
            x = L['cx'] - L['w'] / 2
            if L['actor']:
                st = ('shape=umlLifeline;participant=umlActor;perimeter=lifelinePerimeter;whiteSpace=nowrap;html=1;'
                      'container=1;dropTarget=0;collapsible=0;recursiveResize=0;verticalAlign=top;spacingTop=62;'
                      'labelBackgroundColor=#FFFFFF;outlineConnect=0;portConstraint=eastwest;size=60;') + V + ('fontStyle=4;' if L.get('underline') else '')
                lw = tw(L['name'])
                if L.get('box'):  # draw.io frames the label itself: the frame follows any renaming
                    st = st.replace('spacingTop=62;', 'spacingTop=%d;' % (54 + ACTOR_BOX_PAD)) + \
                        'labelBorderColor=#000000;labelPadding=%d;' % ACTOR_BOX_PAD
                    lw += 2 * ACTOR_BOX_PAD + 2
                ext = (L['cx'] - lw / 2, top, L['cx'] + lw / 2, bottom)
            else:
                st = ('shape=umlLifeline;perimeter=lifelinePerimeter;whiteSpace=wrap;html=1;container=1;'
                      'dropTarget=0;collapsible=0;recursiveResize=0;outlineConnect=0;portConstraint=eastwest;'
                      'size=40;') + V + ('fontStyle=4;' if L.get('underline') else '')
                ext = None
            label = esc(L['name'])
            ids[k] = d.vertex(label, st, x, top, L['w'], h, ext=ext, kind='lifeline')
            if L['actor'] and L.get('system') in (True, 'bar'):
                d.head_bar(ids[k], L['cx'], top + 7.5)
        actid = {}
        for k in self.order:
            L = self.lls[k]
            for i, (y0, y1) in enumerate(self.acts[k]):
                actid[(k, i)] = d.vertex('', 'points=[];perimeter=orthogonalPerimeter;outlineConnect=0;'
                                         'targetShapes=umlLifeline;portConstraint=eastwest;' + V,
                                         L['cx'] - 5, y0, 10, y1 - y0, parent=ids[k], kind='child')
        seps = []
        for it in self.items:
            if it[0] == 'frag':
                f = it[1]
                pw = up(tw(f['op'], bold=True) + 26)
                st = f'shape=umlFrame;whiteSpace=wrap;html=1;pointerEvents=0;width={pw};height=20;fontStyle=1;' + V
                d.vertex(esc(f['op']), st, f['x0'], f['top'], f['x1'] - f['x0'], f['bottom'] - f['top'],
                         kind='fragment')
                for j, (gy, g, gx) in enumerate(f['guards']):
                    if gx is None:
                        gx = f['x0'] + (pw + 8 if j == 0 else 8)
                    d.text(g, gx, gy + 2, size=11, style='verticalAlign=top;labelBackgroundColor=#FFFFFF;')
                for sy in f['seps']:
                    seps.append((f['x0'], sy, f['x1']))
            elif it[0] == 'ref':
                _, text, x0, x1, top, h = it
                st = ('shape=umlFrame;whiteSpace=wrap;html=1;pointerEvents=0;width=40;height=20;fontStyle=1;'
                      'swimlaneFillColor=#FFFFFF;') + V
                d.vertex('ref', st, x0, top, x1 - x0, h, kind='fragment')
                d.text(text, (x0 + x1) / 2 - tw(text) / 2 - 5, top + h / 2 - 8, align='center')
            elif it[0] == 'note':
                _, text, x, top, w, h = it
                d.note(text, x, top, w=w, h=h)
        for x0, sy, x1 in seps:
            d.edge(None, None, 'endArrow=none;dashed=1;', sp=(x0, sy), tp=(x1, sy), route='straight')

        def anchor(k, x, y, side):
            L = self.lls[k]
            for i, (y0, y1) in enumerate(self.acts[k]):
                if y0 <= y <= y1:
                    return actid[(k, i)], (0 if side == 'L' else 1, round((y - y0) / (y1 - y0), 4))
            lx = L['cx'] - L['w'] / 2
            return ids[k], (round((x - lx) / L['w'], 4), round((y - L['top']) / (bottom - L['top']), 4))

        def xat(k, y, toward):
            L = self.lls[k]
            if L['created'] and abs(y - (L['top'] + 20)) < 1:
                return L['cx'] - L['w'] / 2 if toward < 0 else L['cx'] + L['w'] / 2
            active = any(y0 <= y <= y1 for (y0, y1) in self.acts[k])
            return L['cx'] + (5 * toward if active else 0)

        for it in self.items:
            if it[0] == 'msg':
                _, a, b, label, kind, y = it
                right = self.lls[b]['cx'] > self.lls[a]['cx']
                xa = xat(a, y, 1 if right else -1)
                xb = xat(b, y, -1 if right else 1)
                sa, fa = anchor(a, xa, y, 'R' if right else 'L')
                if self.lls[b]['created'] and abs(y - (self.lls[b]['top'] + 20)) < 1:
                    sb, fb = ids[b], (0 if right else 1, round(20 / (bottom - self.lls[b]['top']), 4))
                else:
                    sb, fb = anchor(b, xb, y, 'L' if right else 'R')
                st = kind + 'verticalAlign=bottom;labelBackgroundColor=none;exitPerimeter=0;entryPerimeter=0;'
                ca, cb = self.lls[a]['cx'], self.lls[b]['cx']
                between = [self.lls[k]['cx'] for k in self.order
                           if min(ca, cb) < self.lls[k]['cx'] < max(ca, cb)]
                lp = 0.5
                if between and xb != xa:
                    gauche = min(ca, cb)
                    nb = min(between)          # label sits in the gap next to the left end
                    lp = ((gauche + nb) / 2 - xa) / (xb - xa)
                d.edge(sa, sb, st, value=esc(label), exit=fa, entry=fb, sp_override=(xa, y), tp_override=(xb, y),
                       lpos=lp)
            elif it[0] == 'self':
                _, a, label, y1, y2, mode = it
                L = self.lls[a]
                st = SYNC + 'align=left;verticalAlign=middle;labelBackgroundColor=none;exitPerimeter=0;entryPerimeter=0;'
                if mode == 'nested':        # bar of the action over the busy bar, shifted right
                    ny0, ny1 = y1 - 6, y2 + 12
                    bid = d.vertex('', 'points=[];perimeter=orthogonalPerimeter;outlineConnect=0;'
                                   'targetShapes=umlLifeline;portConstraint=eastwest;' + V,
                                   L['cx'], ny0, 10, ny1 - ny0, parent=ids[a], kind='child')
                    x = L['cx'] + 10
                    s1 = s2 = bid
                    f1, f2 = [(1, round((v - ny0) / (ny1 - ny0), 4)) for v in (y1, y2)]
                else:                       # loop from the top to the bottom of the bar
                    x = xat(a, y1, 1)
                    s1, f1 = anchor(a, x, y1, 'R')
                    s2, f2 = anchor(a, x, y2, 'R')
                d.edge(s1, s2, st, value=esc(label), exit=f1, entry=f2, route='poly',
                       pts=[(x + 30, y1), (x + 30, y2)], loff=(6, 0), sp_override=(x, y1), tp_override=(x, y2))
            elif it[0] == 'found':
                _, b, label, y = it
                xb = xat(b, y, -1)
                sb, fb = anchor(b, xb, y, 'L')
                x0 = self.minx - max(60, tw(label, 11) + 30)
                st = SYNC + 'startArrow=oval;startFill=1;startSize=6;verticalAlign=bottom;labelBackgroundColor=none;entryPerimeter=0;'
                d.edge(None, sb, st, value=esc(label), sp=(x0, y), entry=fb, tp_override=(xb, y))
        return ids
