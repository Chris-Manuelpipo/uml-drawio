#!/usr/bin/env python3
"""Build .drawio files from Python diagram descriptions, then lint each diagram.

A description file is a Python module that imports dio and decorates functions that
return a Diagram:

    from dio import Diagram, diagram

    @diagram
    def d_use_cases():
        d = Diagram('03_use_cases')     # -> 03_use_cases.drawio
        ...
        return d

Usage:
    python3 generate.py diagrams_src/*.py -o diagrams/
    python3 generate.py diagrams_src/seq.py -o diagrams/ --only 05 06     names starting with 05 or 06
    python3 generate.py ... --force                                      also overwrite hand-edited files

Hand-edit protection: the SHA-256 of every file written is kept in <out>/.uml-drawio.json.
If a .drawio no longer matches it, it was edited in draw.io and is NOT overwritten
(unless --force). Edit such a file in place instead (see drawio_io.py).
"""
import argparse
import hashlib
import importlib.util
import json
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import dio  # noqa: E402


def sha(text):
    return hashlib.sha256(text.encode('utf-8')).hexdigest()


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('sources', nargs='+', help='Python description files')
    ap.add_argument('-o', '--out', required=True, help='output folder for .drawio files')
    ap.add_argument('--only', nargs='*', default=[], help='only diagrams whose name starts with these prefixes')
    ap.add_argument('--force', action='store_true', help='overwrite files edited by hand')
    a = ap.parse_args()

    for src in a.sources:
        p = pathlib.Path(src).resolve()
        sys.path.insert(0, str(p.parent))
        spec = importlib.util.spec_from_file_location(p.stem, p)
        spec.loader.exec_module(importlib.util.module_from_spec(spec))

    out = pathlib.Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    reg_path = out / '.uml-drawio.json'
    reg = json.loads(reg_path.read_text()) if reg_path.exists() else {}
    issues = 0
    for name, fn in dio.DIAGRAMS.items():
        if a.only and not any(name.startswith(x) for x in a.only):
            continue
        try:
            d = fn()
        except ValueError as e:          # a rule broken in the description (e.g. seqdsl kind='system')
            print(f'{name:40s} ERROR: {e}')
            issues += 1
            continue
        f = out / (d.name + '.drawio')
        if f.exists() and not a.force:
            cur = sha(f.read_text(encoding='utf-8'))
            if reg.get(f.name) != cur:
                print(f'{d.name:40s} SKIPPED: edited by hand (use --force to overwrite)')
                continue
        probs = d.lint()
        xml = d.to_xml()
        f.write_text(xml, encoding='utf-8')
        reg[f.name] = sha(xml)
        print(f'{d.name:40s}', 'OK' if not probs else f'{len(probs)} issue(s)')
        for pr in probs:
            print('    ', pr)
        issues += len(probs)
    reg_path.write_text(json.dumps(reg, indent=1, sort_keys=True))
    sys.exit(1 if issues else 0)


if __name__ == '__main__':
    main()
