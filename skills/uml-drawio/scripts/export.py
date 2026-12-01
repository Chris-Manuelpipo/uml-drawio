#!/usr/bin/env python3
"""Export .drawio files to PDF (vector), PNG or SVG with the real draw.io renderer.

Engines, tried in order (force one with --engine):
  cli     draw.io desktop CLI (drawio / draw.io), the official exporter. Supports pdf, png, svg.
  viewer  draw.io viewer (viewer-static.min.js) in headless Chrome/Chromium, fully offline.
          The viewer is taken from $UML_DRAWIO_VIEWER or from the VS Code extension
          hediet.vscode-drawio. Supports pdf (cropped with pdfcrop if present) and png.

Usage:
    python3 export.py diagrams/                      every .drawio in the folder -> PDF next to them
    python3 export.py a.drawio b.drawio -o out/ -f png
    python3 export.py diagrams/ -f pdf -f png -o figures/
"""
import argparse
import glob
import html
import json
import os
import pathlib
import platform
import re
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor

CLI_PATHS = ['/Applications/draw.io.app/Contents/MacOS/draw.io',
             os.path.expandvars(r'%ProgramFiles%\draw.io\draw.io.exe'),
             os.path.expandvars(r'%LOCALAPPDATA%\Programs\draw.io\draw.io.exe')]


def find_cli():
    for name in ('drawio', 'draw.io'):
        if shutil.which(name):
            return shutil.which(name)
    return next((p for p in CLI_PATHS if os.path.isfile(p)), None)


def find_viewer():
    env = os.environ.get('UML_DRAWIO_VIEWER')
    if env and os.path.isfile(env):
        return env
    pat = os.path.join(os.path.expanduser('~'), '.vscode*', 'extensions', 'hediet.vscode-drawio-*',
                       'drawio', 'src', 'main', 'webapp', 'js', 'viewer-static.min.js')
    found = sorted(glob.glob(pat))
    return found[-1] if found else None


def find_chrome():
    for name in ('google-chrome', 'google-chrome-stable', 'chromium', 'chromium-browser', 'chrome', 'msedge'):
        if shutil.which(name):
            return shutil.which(name)
    for p in ('/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
              '/Applications/Chromium.app/Contents/MacOS/Chromium',
              os.path.expandvars(r'%ProgramFiles%\Google\Chrome\Application\chrome.exe'),
              os.path.expandvars(r'%ProgramFiles(x86)%\Microsoft\Edge\Application\msedge.exe')):
        if os.path.isfile(p):
            return p
    return None


# ------------------------------------------------------------------ cli engine
def export_cli(cli, src, out, fmt):
    cmd = [cli, '--export', '--format', fmt, '--output', str(out)]
    cmd += ['--crop'] if fmt == 'pdf' else ['--scale', '2', '--border', '10'] if fmt == 'png' else ['--border', '10']
    cmd += [str(src)]
    if platform.system() == 'Linux':
        cmd.insert(1, '--no-sandbox')
        if not os.environ.get('DISPLAY') and not os.environ.get('WAYLAND_DISPLAY') and shutil.which('xvfb-run'):
            cmd = ['xvfb-run', '-a'] + cmd
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=240)
    if r.returncode != 0 or not out.exists():
        raise RuntimeError(f'draw.io CLI failed on {src.name}: {r.stderr.strip()[-400:]}')


# ------------------------------------------------------------------ viewer engine
def page_html(xml, viewer, w, h, printing):
    config = json.dumps({'nav': False, 'resize': False, 'toolbar': '', 'border': 0, 'xml': xml})
    style = 'html,body{margin:0;padding:0;background:#fff}'
    if printing:  # a single page large enough for the whole diagram, never split
        style += ('@page{size:%dpx %dpx;margin:0}'
                  '*{break-inside:avoid !important;page-break-inside:avoid !important}') % (w, h)
    return ('<!DOCTYPE html><html><head><meta charset="utf-8"><style>%s</style></head><body>'
            '<div class="mxgraph" style="max-width:none;border:0" data-mxgraph="%s"></div>'
            '<script src="%s"></script></body></html>') % (style, html.escape(config),
                                                           pathlib.Path(viewer).resolve().as_uri())


def crop_png(png, margin=20):
    from PIL import Image, ImageChops
    im = Image.open(png).convert('RGB')
    box = ImageChops.difference(im, Image.new('RGB', im.size, (255, 255, 255))).getbbox()
    if box:
        x0, y0, x1, y1 = box
        im = im.crop((max(0, x0 - margin), max(0, y0 - margin),
                      min(im.width, x1 + margin), min(im.height, y1 + margin)))
    im.save(png)


def export_viewer(viewer, chrome, src, out, fmt):
    if fmt == 'svg':
        raise RuntimeError('SVG export needs the draw.io desktop CLI (engine "cli")')
    xml = src.read_text(encoding='utf-8')
    m = re.search(r'pageWidth="(\d+)" pageHeight="(\d+)"', xml)
    w, h = (int(m.group(1)), int(m.group(2))) if m else (2400, 1800)
    w, h = max(w, 1200) + 400, max(h, 1200) + 400
    common = ['--headless=new', '--disable-gpu', '--no-first-run', '--hide-scrollbars',
              '--allow-file-access-from-files', '--virtual-time-budget=6000']
    with tempfile.TemporaryDirectory() as tmp:
        tmp = pathlib.Path(tmp)
        hp = tmp / 'page.html'
        hp.write_text(page_html(xml, viewer, w, h, fmt == 'pdf'), encoding='utf-8')
        common.append(f'--user-data-dir={tmp / "profile"}')
        if fmt == 'pdf':
            raw = tmp / 'raw.pdf'
            subprocess.run([chrome, *common, '--run-all-compositor-stages-before-draw', '--no-pdf-header-footer',
                            f'--print-to-pdf={raw}', hp.as_uri()], check=True, capture_output=True, timeout=240)
            if shutil.which('pdfcrop'):
                subprocess.run(['pdfcrop', '--margins', '4', str(raw), str(out)], check=True, capture_output=True)
            else:
                shutil.copy(raw, out)
                print(f'  warning: pdfcrop not found, {out.name} is not cropped', file=sys.stderr)
        else:
            subprocess.run([chrome, *common, '--force-device-scale-factor=2', f'--window-size={w},{h}',
                            f'--screenshot={out}', hp.as_uri()], check=True, capture_output=True, timeout=240)
            crop_png(out)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('inputs', nargs='+', help='.drawio files or folders')
    ap.add_argument('-o', '--out', help='output folder (default: next to each source)')
    ap.add_argument('-f', '--format', action='append', choices=['pdf', 'png', 'svg'],
                    help='output format, repeatable (default: pdf)')
    ap.add_argument('--engine', choices=['auto', 'cli', 'viewer'], default='auto')
    ap.add_argument('-j', type=int, default=2, help='parallel exports (default 2)')
    a = ap.parse_args()
    fmts = a.format or ['pdf']

    files = []
    for i in a.inputs:
        p = pathlib.Path(i)
        files += sorted(p.glob('*.drawio')) if p.is_dir() else [p]
    if not files:
        sys.exit('No .drawio file to export.')

    cli = find_cli() if a.engine in ('auto', 'cli') else None
    viewer = chrome = None
    if not cli:
        if a.engine == 'cli':
            sys.exit('draw.io desktop CLI not found (install draw.io desktop: https://github.com/jgraph/drawio-desktop).')
        viewer, chrome = find_viewer(), find_chrome()
        if not (viewer and chrome):
            sys.exit('No export engine found. Install draw.io desktop (recommended), or Chrome/Chromium plus the '
                     'VS Code extension hediet.vscode-drawio (or set UML_DRAWIO_VIEWER to viewer-static.min.js).')
    print('engine:', 'draw.io CLI' if cli else 'draw.io viewer + headless Chrome', file=sys.stderr)

    def job(args):
        src, fmt = args
        dest = pathlib.Path(a.out) if a.out else src.parent
        dest.mkdir(parents=True, exist_ok=True)
        out = (dest / (src.stem + '.' + fmt)).resolve()
        if cli:
            export_cli(cli, src.resolve(), out, fmt)
        else:
            export_viewer(viewer, chrome, src.resolve(), out, fmt)
        return out

    errors = 0
    with ThreadPoolExecutor(max_workers=max(1, a.j)) as pool:
        futures = [(f, pool.submit(job, (f, fmt))) for f in files for fmt in fmts]
        for f, fut in futures:
            try:
                print('exported', os.path.relpath(fut.result()))
            except Exception as e:  # noqa: BLE001
                errors += 1
                print('FAILED', f, '-', e, file=sys.stderr)
    sys.exit(1 if errors else 0)


if __name__ == '__main__':
    main()
