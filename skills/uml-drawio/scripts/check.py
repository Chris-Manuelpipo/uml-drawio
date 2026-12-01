#!/usr/bin/env python3
"""Check that everything the skill needs is installed, and print how to install what is missing.
Run it once on a new machine:  python3 check.py
"""
import platform
import shutil
import sys
import pathlib

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
OS = platform.system()
ok = True


def report(good, what, fix=None, optional=False):
    global ok
    print(('  ok   ' if good else '  --   ' if optional else '  MISSING ') + what)
    if not good and fix:
        print('         -> ' + fix)
    if not good and not optional:
        ok = False


print('uml-drawio requirements')
report(sys.version_info >= (3, 8), f'Python 3.8+ (found {platform.python_version()})', 'install a recent Python 3')
try:
    import PIL  # noqa: F401
    report(True, 'Pillow')
except ImportError:
    report(False, 'Pillow (text measurement)', 'pip install pillow')
else:
    import dio
    report(dio._find_font(dio._FONT_FILES[(0, 0)]) is not None, 'Liberation Sans or Arial font', {
        'Linux': 'sudo apt install fonts-liberation   (Fedora: sudo dnf install liberation-sans-fonts)',
        'Darwin': 'Arial ships with macOS; or set UML_DRAWIO_FONT_DIR to a folder holding LiberationSans-*.ttf',
    }.get(OS, 'Arial ships with Windows; or set UML_DRAWIO_FONT_DIR'))

import export  # noqa: E402
cli = export.find_cli()
viewer, chrome = export.find_viewer(), export.find_chrome()
report(bool(cli), 'draw.io desktop CLI (export engine, recommended)', {
    'Linux': 'download the .deb/.rpm/AppImage from https://github.com/jgraph/drawio-desktop/releases '
             '(headless servers: also install xvfb)',
    'Darwin': 'brew install --cask drawio',
}.get(OS, 'winget install JGraph.Draw'), optional=bool(viewer and chrome))
if not cli:
    report(bool(chrome), 'Chrome / Chromium (fallback export engine)', 'install Google Chrome or Chromium',
           optional=False)
    report(bool(viewer), 'draw.io viewer from VS Code extension hediet.vscode-drawio (fallback engine)',
           'code --install-extension hediet.vscode-drawio   (or set UML_DRAWIO_VIEWER to viewer-static.min.js)')
    report(bool(shutil.which('pdfcrop')), 'pdfcrop (crops PDFs of the fallback engine)',
           'sudo apt install texlive-extra-utils   (macOS: part of MacTeX)', optional=True)
print('ready' if ok else 'some requirements are missing (see above)')
sys.exit(0 if ok else 1)
