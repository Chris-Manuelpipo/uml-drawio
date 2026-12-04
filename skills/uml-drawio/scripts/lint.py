#!/usr/bin/env python3
"""Check any .drawio file (generated or edited by hand) against the house style and a profile.

    python3 lint.py diagrams/                 every .drawio in the folder, profile gi
    python3 lint.py a.drawio --profile standard

Checks: overlapping shapes, dangling edges, shapes off the 10 px grid (--grid), colours other than
black on white, fonts other than Helvetica, keywords «...» that are not standard UML, secondary
actors in system sequence diagrams (both profiles), and per profile: frames (gi: none allowed),
sequence lifeline names (gi: ':Name' underlined).
Exit code 1 if any problem is found. Warnings (W) are worth a look; errors (E) must be fixed.
"""
import argparse
import html
import pathlib
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from drawio_io import cells, is_ssd_name, is_system_lifeline, kind, load, plain, style_dict  # noqa: E402

STANDARD_KEYWORDS = {
    # UML 2.5 keywords and standard profile
    'actor', 'include', 'extend', 'interface', 'enumeration', 'datatype', 'dataType', 'primitive',
    'component', 'artifact', 'device', 'executionEnvironment', 'manifest', 'deploy', 'deployment spec',
    'deploymentSpec', 'use', 'import', 'access', 'merge', 'create', 'destroy', 'instantiate', 'call', 'send',
    'trace', 'refine', 'derive', 'realize', 'abstraction', 'substitute', 'subsystem', 'signal', 'exception',
    'auxiliary', 'focus', 'type', 'utility', 'metaclass', 'specification', 'implementationClass', 'file',
    'document', 'library', 'script', 'executable', 'source', 'process', 'service', 'framework', 'modelLibrary',
    'systemModel', 'buildComponent', 'entity', 'implement', 'precondition', 'postcondition',
    'localPrecondition', 'localPostcondition', 'selection', 'transformation', 'datastore', 'centralBuffer',
    'iterative', 'parallel', 'stream', 'structured', 'singleExecution', 'decisionInput', 'external',
    'multicast', 'multireceive', 'occurrence', 'apply', 'profile', 'stereotype', 'model', 'boundary',
    'control', 'enum', 'abstract', 'protocol',
}
PROFILE_KEYWORDS = {'gi': {'system'}, 'standard': set()}
NEUTRAL = {'#000000', '#000', '#ffffff', '#fff', 'none', 'default', 'inherit', ''}
COLOR_KEYS = ('strokeColor', 'fillColor', 'fontColor', 'labelBackgroundColor', 'swimlaneFillColor')
CONTAINERS = ('umlFrame', 'container', 'group', 'table', 'umlLifeline', 'shape=module')


CALL = re.compile(r'^(\[[^\]]*\]\s*)?(\*\s*)?(\w+\s*:?=\s*)?(\w+)\(.*\)$', re.S)


def is_call_name(label):
    """'submitCredentials()', 'login(id, pwd)', '[ok] save(l)', 'l := find(id)'."""
    m = CALL.match(' '.join(label.split()))
    return bool(m) and m.group(4)[0].islower() and '_' not in m.group(4)


def secondary_actors(name, allc, pre=''):
    """System sequence diagram (name starting with ssd, or a :System lifeline): it shows only the
    primary actor(s) and the system. Any system actor lifeline (barred head or «system») is a
    secondary actor, except a primary actor placed left of the system (e.g. a gateway that starts
    the use case)."""
    lls = {}
    for cid, c, value in allc:
        st = style_dict(c.get('style'))
        g = c.find('mxGeometry')
        if st.get('shape') != 'umlLifeline' or g is None:
            continue
        text = html.unescape(plain(value))
        actor = st.get('participant') == 'umlActor'
        lls[cid] = dict(name=re.sub(r'^«[^»]*»\s*\|?\s*', '', text), actor=actor,
                        cx=float(g.get('x', 0)) + float(g.get('width', 0)) / 2,
                        system_actor=actor and '«system»' in text)
    for cid, c, value in allc:              # barred head: a line drawn as a child of the lifeline
        if kind(c) == 'line' and lls.get(c.get('parent'), {}).get('actor'):
            lls[c.get('parent')]['system_actor'] = True
    if not (is_ssd_name(name) or any(is_system_lifeline(ll['name']) for ll in lls.values())):
        return []
    system = next((ll for ll in lls.values() if is_system_lifeline(ll['name'])), None) or \
        min((ll for ll in lls.values() if not ll['actor']), key=lambda ll: ll['cx'], default=None)
    return [f'E {pre}{cid}: secondary actor "{ll["name"]}" in a system sequence diagram - it shows only '
            'the primary actor(s) and the system as a black box: remove this lifeline and its exchanges, '
            "keep the system's replies to the primary actor"
            for cid, ll in lls.items()
            if ll['system_actor'] and (system is None or ll['cx'] > system['cx'])]


def lint_file(path, profile, grid=False):
    out = []
    tree, pages = load(path)
    for pno, root in enumerate(pages):
        pre = f'p{pno} ' if len(pages) > 1 else ''
        allc = list(cells(root))
        ids = {cid for cid, _, _ in allc}
        boxes = {}
        is_seq = any(style_dict(c.get('style')).get('shape') == 'umlLifeline' for _, c, _ in allc)
        parent = {cid: c.get('parent') for cid, c, _ in allc}
        lifeline = {cid: style_dict(c.get('style')) for cid, c, _ in allc
                    if style_dict(c.get('style')).get('shape') == 'umlLifeline'}
        if is_seq:
            out += secondary_actors(pathlib.Path(path).stem, allc, pre)

        def owner(ref):  # lifeline holding a message end (directly or through an activation bar)
            while ref is not None and ref not in lifeline:
                ref = parent.get(ref)
            return ref

        def between_objects(e):  # two different object lifelines, no actor: a method call
            a, b = owner(e.get('source')), owner(e.get('target'))
            return a is not None and b is not None and a != b and \
                all(lifeline[x].get('participant') != 'umlActor' for x in (a, b))
        for cid, c, value in allc:
            k = kind(c)
            st = style_dict(c.get('style'))
            text = plain(value)
            if k == 'layer':
                continue
            # colours and fonts
            for key in COLOR_KEYS:
                v = (st.get(key) or '').lower()
                if v not in NEUTRAL:
                    out.append(f'W {pre}{cid}: {key}={v} (house style is black on white)')
            ff = st.get('fontFamily')
            if ff and ff.lower() not in ('helvetica', 'arial'):
                out.append(f'W {pre}{cid}: fontFamily={ff} (house style is Helvetica)')
            # keywords
            for kw in re.findall(r'«(\S[^»]*?\S|\S)»|&lt;&lt;(.+?)&gt;&gt;|<<(.+?)>>', value or ''):
                kw = next(x for x in kw if x).strip()
                if kw not in STANDARD_KEYWORDS | PROFILE_KEYWORDS[profile]:
                    out.append(f'E {pre}{cid}: keyword «{kw}» is not standard UML (use a qualified name, a note, or nothing)')
            if re.search(r'<<|&lt;&lt;', value or ''):
                out.append(f'W {pre}{cid}: write keywords with guillemets « » rather than << >>')
            # edges
            if k == 'edge':
                if st.get('endArrow') == 'none' and st.get('startArrow', 'none') == 'none' and not text:
                    continue  # plain line (operand separator, decoration): may float
                for end in ('source', 'target'):
                    ref = c.get(end)
                    if ref is None:
                        out.append(f'E {pre}{cid}: edge has no {end} (dangling, will not follow the shape)')
                    elif ref not in ids:
                        out.append(f'E {pre}{cid}: edge {end} {ref} does not exist')
                if profile == 'gi' and is_seq and text and st.get('dashed') != '1' \
                        and st.get('endArrow') in ('block', 'open') and not is_call_name(text):
                    looks_call = re.search(r'\w\(.*\)\s*$', ' '.join(text.split()))
                    if looks_call or between_objects(c):
                        out.append(f'E {pre}{cid}: method call "{text[:40]}" must be written in camelCase '
                                   'with parentheses, e.g. findAccount(id) (profile gi)')
                continue
            # frames
            if st.get('shape') == 'umlFrame' and profile == 'gi' and \
                    re.match(r'(uc|sd|class|cd|stm|sm|act|ad|pkg|cmp|dep|obj|ibd|bdd|interaction)\b', text):
                out.append(f'E {pre}{cid}: UML frame ("{text[:20]}") - profile gi uses no frame around diagrams')
            # lifelines
            if st.get('shape') == 'umlLifeline':
                raw = value or ''
                underlined = '<u>' in raw or (int(st.get('fontStyle', '0') or 0) & 4)
                name = re.sub(r'^«[^»]*»\s*\|?\s*', '', text)
                if profile == 'gi' and not (name.startswith(':') and underlined):
                    out.append(f'E {pre}{cid}: lifeline "{text}" must be written ":Name" and underlined (profile gi)')
                if profile == 'gi' and '«system»' in text:
                    out.append(f'E {pre}{cid}: «system» in a sequence diagram - profile gi draws system actors '
                               'with a barred head only')
            g = c.find('mxGeometry')
            if g is None or g.get('relative') == '1':
                continue
            x, y = float(g.get('x', 0)), float(g.get('y', 0))
            w, h = float(g.get('width', 0)), float(g.get('height', 0))
            off = lambda v, s: v % 10 and (v + s / 2) % 10  # noqa: E731  corner or centre on the grid
            if grid and c.get('parent') in ('1', None) and (off(x, w) or off(y, h)):
                out.append(f'W {pre}{cid}: position {x:g},{y:g} is off the 10 px grid')
            if c.get('parent') in ('1', None) and not any(t in (c.get('style') or '') for t in CONTAINERS) \
                    and w and h and st.get('shape') != 'umlFrame' and 'text' not in st and 'line' not in st:
                boxes[cid] = (x, y, x + w, y + h, text)
        b = list(boxes.items())
        for i in range(len(b)):
            for j in range(i + 1, len(b)):
                (a, (ax0, ay0, ax1, ay1, at)), (c2, (bx0, by0, bx1, by1, bt)) = b[i], b[j]
                inside = (ax0 <= bx0 and ay0 <= by0 and ax1 >= bx1 and ay1 >= by1) or \
                         (bx0 <= ax0 and by0 <= ay0 and bx1 >= ax1 and by1 >= ay1)
                if ax0 < bx1 and bx0 < ax1 and ay0 < by1 and by0 < ay1 and not inside:
                    out.append(f'E {pre}overlap {a} "{at[:20]}" / {c2} "{bt[:20]}"')
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('inputs', nargs='+')
    ap.add_argument('--profile', choices=['gi', 'standard'], default='gi')
    ap.add_argument('--grid', action='store_true', help='also flag top-level shapes off the 10 px grid')
    a = ap.parse_args()
    files = []
    for i in a.inputs:
        p = pathlib.Path(i)
        files += sorted(p.glob('*.drawio')) if p.is_dir() else [p]
    bad = 0
    for f in files:
        probs = lint_file(f, a.profile, a.grid)
        print(f'{f.name:40s}', 'OK' if not probs else f'{len(probs)} problem(s)')
        for p in probs:
            print('    ', p)
        bad += bool(probs)
    sys.exit(1 if bad else 0)


if __name__ == '__main__':
    main()
