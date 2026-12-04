#!/usr/bin/env python3
"""Read and edit an existing .drawio file in place, cell by cell, without touching the
layout of anything else. Use this on diagrams that were edited by hand.

    python3 drawio_io.py list FILE [--page N]            one line per cell: id, kind, geometry, text
    python3 drawio_io.py decompress FILE                  rewrite compressed pages as plain XML
    python3 drawio_io.py set FILE ID [--value TEXT] [--style k=v ...] [--unstyle k ...]
                                     [--geom x,y,w,h] [--move dx,dy] [--page N]
    python3 drawio_io.py delete FILE ID [--page N]        delete a cell, its children and attached edges

Changes are written back to FILE (uncompressed). Text values are draw.io HTML when the
style contains html=1 (use <br> for line breaks, <u>..</u> to underline).
Library use: load(path) -> (tree, pages), where pages is a list of <root> elements; save(path, tree).
"""
import argparse
import base64
import re
import sys
import unicodedata
import urllib.parse
import xml.etree.ElementTree as ET
import zlib


def _inflate(text):
    raw = base64.b64decode(text)
    xml = zlib.decompress(raw, -15).decode('utf-8')
    return ET.fromstring(urllib.parse.unquote(xml))


def load(path):
    tree = ET.parse(path)
    pages = []
    for dg in tree.getroot().iter('diagram'):
        model = dg.find('mxGraphModel')
        if model is None and (dg.text or '').strip():  # compressed page
            model = _inflate(dg.text.strip())
            dg.text = None
            dg.append(model)
        pages.append(model.find('root'))
    if not pages and tree.getroot().tag == 'mxGraphModel':
        pages.append(tree.getroot().find('root'))
    return tree, pages


def save(path, tree):
    ET.indent(tree, space='  ')
    tree.write(path, encoding='utf-8', xml_declaration=False)


def plain(value):
    v = re.sub(r'<br\s*/?>|<hr[^>]*>', ' | ', value or '')
    v = re.sub(r'<[^>]+>', '', v)
    return re.sub(r'&nbsp;', ' ', v).strip()


def geom(cell):
    g = cell.find('mxGeometry')
    if g is None:
        return None
    return tuple(float(g.get(k, 0)) for k in ('x', 'y', 'width', 'height'))


def style_dict(s):
    d = {}
    for part in (s or '').split(';'):
        if part:
            k, _, v = part.partition('=')
            d[k] = v if _ else None
    return d


def style_str(d):
    return ''.join(f'{k}={v};' if v is not None else f'{k};' for k, v in d.items())


def kind(cell):
    if cell.get('edge') == '1':
        return 'edge'
    if cell.get('vertex') == '1':
        st = style_dict(cell.get('style'))
        return st.get('shape') or next(iter(st), 'vertex')
    return 'layer'


def cells(root):
    """Yield (id, mxCell, value) for every cell, including cells wrapped in <object>."""
    for el in root:
        if el.tag == 'mxCell':
            yield el.get('id'), el, el.get('value')
        elif el.tag in ('object', 'UserObject'):
            c = el.find('mxCell')
            if c is not None:
                yield el.get('id'), c, el.get('label')


# System sequence diagrams, recognised the same way by lint.py and seqdsl.py
SSD_NAME = re.compile(r'(\d+[a-z]?[_-])?ssd', re.I)     # ssd_cu01, 02_ssd_borrow, 04a_ssd_...


def is_ssd_name(name):
    """File or diagram name of a system sequence diagram: starts with ssd, after an optional
    number prefix such as 02_ or 04a_."""
    return bool(SSD_NAME.match(name))


def is_system_lifeline(name):
    """Lifeline of the system seen as a black box: :System, :Système, :Systeme (any case)."""
    folded = unicodedata.normalize('NFKD', name).encode('ascii', 'ignore').decode().strip().lower()
    return folded in (':system', ':systeme')


def find(root, cid):
    """Return (owner, mxCell): owner holds the id and the text (the <object> wrapper if any)."""
    for el in root.iter():
        if el.get('id') == cid:
            if el.tag == 'mxCell':
                return el, el
            if el.tag in ('object', 'UserObject'):
                return el, el.find('mxCell')
    sys.exit(f'cell {cid} not found')


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('cmd', choices=['list', 'decompress', 'set', 'delete'])
    ap.add_argument('file')
    ap.add_argument('id', nargs='?')
    ap.add_argument('--page', type=int, default=0)
    ap.add_argument('--value')
    ap.add_argument('--style', nargs='*', default=[])
    ap.add_argument('--unstyle', nargs='*', default=[])
    ap.add_argument('--geom')
    ap.add_argument('--move')
    a = ap.parse_args()
    tree, pages = load(a.file)
    root = pages[a.page]

    if a.cmd == 'list':
        for cid, c, value in cells(root):
            k = kind(c)
            if k == 'layer':
                continue
            g = geom(c)
            where = f'{c.get("source")}->{c.get("target")}' if k == 'edge' else \
                (','.join(f'{v:g}' for v in g) if g else '')
            par = c.get('parent') or '-'
            print(f'{cid:14s} {k:16s} {where:24s} parent={par:8s} {plain(value)[:70]}')
        return
    if a.cmd in ('set', 'delete') and not a.id:
        sys.exit('missing cell id')
    if a.cmd == 'set':
        owner, c = find(root, a.id)
        if a.value is not None:
            owner.set('label' if owner is not c else 'value', a.value)
        if a.style or a.unstyle:
            d = style_dict(c.get('style'))
            for kv in a.style:
                k, _, v = kv.partition('=')
                d[k] = v
            for k in a.unstyle:
                d.pop(k, None)
            c.set('style', style_str(d))
        g = c.find('mxGeometry')
        if a.geom:
            for k, v in zip(('x', 'y', 'width', 'height'), a.geom.split(',')):
                g.set(k, v)
        if a.move:
            dx, dy = (float(v) for v in a.move.split(','))
            g.set('x', f'{float(g.get("x", 0)) + dx:g}')
            g.set('y', f'{float(g.get("y", 0)) + dy:g}')
    elif a.cmd == 'delete':
        doomed = {a.id}
        changed = True
        while changed:
            changed = False
            for cid, c, _ in cells(root):
                if cid not in doomed and (c.get('parent') in doomed or c.get('source') in doomed
                                          or c.get('target') in doomed):
                    doomed.add(cid)
                    changed = True
        for parent in list(root.iter()):
            for ch in list(parent):
                cid = ch.get('id') if ch.tag in ('mxCell', 'object', 'UserObject') else None
                if cid in doomed:
                    parent.remove(ch)
        print('deleted', ', '.join(sorted(doomed)))
    save(a.file, tree)


if __name__ == '__main__':
    main()
