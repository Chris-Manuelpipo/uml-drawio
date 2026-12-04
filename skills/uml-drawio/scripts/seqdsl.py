"""Small DSL for sequence diagrams (system and technical).

A script is a list of instructions:
    ('m', a, b, label)          synchronous message (filled arrow)
    ('as', a, b, label)         asynchronous message (open arrow)
    ('r', a, b, label)          reply (dashed)
    ('self', a, label[, h])     action of a on itself: the loop leaves at the top of an activation
                                bar and comes back at its bottom (bar managed automatically)
    ('act', a) / ('deact', a)   start / end of activation
    ('alt', guard) ('else', guard) ('opt', guard) ('loop', guard) ('end',)
    ('ref', text, a, b)         "ref" fragment covering lifelines a to b
    ('new', a, b[, label])      creation message (b starts where it is created)
    ('found', b, label)         found message (from outside the diagram)
Lifelines are placed left to right; the gap between two neighbours is computed
from the longest label exchanged between them.
"""
from dio import Diagram, Seq, tw, nl, SYNC, REPLY, ACTOR_BOX_PAD
from drawio_io import is_ssd_name, is_system_lifeline

ASYNC = 'endArrow=open;endSize=8;'
SYS_ACTORS = ('sys_actor', 'sys_actor_kw')


def check_kind(name, lifelines, kind):
    """A system sequence diagram shows only the primary actor(s) and the system as a black box:
    raise ValueError for any secondary actor, i.e. a system actor placed after the system.
    kind None: system if the name starts with ssd (after an optional number prefix such as 04a_)
    or a lifeline is named :System / :Système, as lint.py decides; otherwise technical (free)."""
    if kind not in (None, 'system', 'technical'):
        raise ValueError(f"{name}: kind must be 'system' or 'technical' (or None to detect it), not {kind!r}")
    if kind is None:
        kind = 'system' if is_ssd_name(name) or any(is_system_lifeline(n) for _, n, _ in lifelines) \
            else 'technical'
    if kind != 'system':
        return
    system = next((i for i, (_, _, t) in enumerate(lifelines) if t == 'obj'), -1)
    secondary = [n for i, (_, n, t) in enumerate(lifelines) if t in SYS_ACTORS and i > system]
    if secondary:
        many = len(secondary) > 1
        raise ValueError(
            f"{name}: secondary actor{'s' * many} {', '.join(secondary)} in a system sequence diagram. It shows "
            "only the primary actor(s) and the system as a black box: remove "
            f"{'these lifelines' if many else 'this lifeline'} and the exchanges with the system, keep the "
            "system's replies to the primary actor. Secondary actors belong to the use case diagram and to "
            "technical sequence diagrams (kind='technical'). A system actor is accepted only as the primary "
            "actor, placed before the system.")


def sequence(name, lifelines, script, min_gap=170, x0=70, first=None, actor_box=True, kind=None):
    """lifelines: list of (key, name, type). type: 'actor' (human), 'sys_actor' (system actor,
    barred head) or 'obj' (object box). A system actor is never shown with «system» in a sequence
    diagram: the old type 'sys_actor_kw' is drawn with a barred head too.
    actor_box: frame actor names with a rectangle under the stick figure (profile gi);
    pass False for profile standard.
    kind: 'system' (system sequence diagram: primary actor(s) and the system only, secondary actors
    refused with a ValueError), 'technical' (lifelines free) or None (detected, see check_kind)."""
    check_kind(name, lifelines, kind)
    d = Diagram(name)
    keys = [k for k, n, t in lifelines]
    idx = {k: i for i, k in enumerate(keys)}
    widths = {}
    ACTORS = ('actor', 'sys_actor', 'sys_actor_kw')
    pad = 2 * ACTOR_BOX_PAD + 2 if actor_box else 0
    kinds = {n: t for k, n, t in lifelines}

    def nw(n):  # width of a lifeline name, frame included
        return tw(n) + (pad if kinds[n] in ACTORS else 0)
    for k, n, t in lifelines:
        widths[k] = 30 if t in ('actor', 'sys_actor', 'sys_actor_kw') else max(110, int(tw(n) + 30))
    # gap between neighbouring lifelines: from the labels they exchange
    gaps = [min_gap] * (len(keys) - 1)
    for ins in script:
        if ins[0] in ('m', 'as', 'r', 'new'):
            a, b = ins[1], ins[2]
            lab = ins[3] if len(ins) > 3 else '«create»'
            i, j = sorted((idx[a], idx[b]))
            need = max(tw(l, 11) for l in lab.split('\n')) + 44
            if ins[0] == 'new':
                need += widths[b] / 2
            span = j - i
            per = need / span
            for g in range(i, j):
                gaps[g] = max(gaps[g], per)
            if span > 1 and ins[0] != 'new':
                # the label sits in the gap next to the receiver: it must fit there
                g = min(idx[a], idx[b])       # gap next to the left end
                gaps[g] = max(gaps[g], need)
        elif ins[0] == 'self':
            i = idx[ins[1]]
            need = max(tw(l, 11) for l in ins[2].split('\n')) + 55 + widths[keys[i + 1]] / 2 \
                if i + 1 < len(keys) else 0
            if i + 1 < len(keys):
                gaps[i] = max(gaps[i], need)
    # lifeline names must not touch
    for g in range(len(gaps)):
        a, b = keys[g], keys[g + 1]
        na = next(n for k, n, t in lifelines if k == a)
        nb = next(n for k, n, t in lifelines if k == b)
        gaps[g] = max(gaps[g], max(widths[a], nw(na)) / 2 + max(widths[b], nw(nb)) / 2 + 22)
    cxs = {}
    x = x0 + max(0, (max(widths[keys[0]], nw(lifelines[0][1])) / 2) - 15)
    for i, k in enumerate(keys):
        cxs[k] = round(x / 10) * 10
        if i < len(gaps):
            x += gaps[i]
    has_actor = any(t in ('actor', 'sys_actor', 'sys_actor_kw') for k, n, t in lifelines)
    s = Seq(d, top=60 if has_actor else 40, first=first or (150 if has_actor else 130))
    for k, n, t in lifelines:
        s.lifeline(k, n, cxs[k], actor=t in ('actor', 'sys_actor', 'sys_actor_kw'),
                   system='bar' if t in ('sys_actor', 'sys_actor_kw') else False,
                   underline=True, box=actor_box)
    left = min(cxs.values())
    right = max(cxs[k] + widths[k] / 2 for k in keys)
    for ins in script:
        if ins[0] == 'self':
            right = max(right, cxs[ins[1]] + 10 + 30 + 8 + max(tw(l, 11) for l in ins[2].split('\n')) - 20)
    lmargin = max(55, max(widths[keys[0]], nw(lifelines[0][1])) / 2 + 8)
    depth = 0
    for ins in script:
        op = ins[0]
        if op == 'm':
            s.msg(ins[1], ins[2], ins[3])
        elif op == 'as':
            s.msg(ins[1], ins[2], ins[3], ASYNC)
        elif op == 'r':
            s.reply(ins[1], ins[2], ins[3])
        elif op == 'self':
            s.selfmsg(ins[1], ins[2], *ins[3:4])
        elif op == 'found':
            s.found(ins[1], ins[2])
        elif op == 'new':
            s.create(ins[1], ins[2], ins[3] if len(ins) > 3 else '«create»')
        elif op == 'act':
            s.activate(ins[1])
        elif op == 'deact':
            s.deactivate(ins[1])
        elif op in ('alt', 'opt', 'loop'):
            fx0 = left - lmargin + 12 * depth
            fx1 = right + 20 - 12 * depth
            s.begin(op, ins[1], fx0, fx1)
            depth += 1
        elif op == 'else':
            s.other(ins[1])
        elif op == 'end':
            s.end()
            depth -= 1
        elif op == 'ref':
            a, b = ins[2], ins[3]
            rx0, rx1 = cxs[a] - widths[a] / 2 - 15, cxs[b] + widths[b] / 2 + 15
            need = tw(ins[1]) + 2 * 50          # the "ref" tab must not touch the text
            if rx1 - rx0 < need:
                c = (rx0 + rx1) / 2
                rx0, rx1 = c - need / 2, c + need / 2
            s.ref(ins[1], rx0, rx1, h=44)
        else:
            raise ValueError(op)
    s.finish()
    return d
