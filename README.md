# uml-drawio

An [Agent Skill](https://agentskills.io) that lets coding agents (Claude Code, Codex, Gemini CLI,
Cursor, …) produce **clean, strictly UML-compliant diagrams as editable draw.io files**, edit
hand-retouched diagrams without breaking their layout, and export them to PDF/PNG/SVG with the
real draw.io renderer.

| Use cases | System sequence | Classes |
|---|---|---|
| ![](examples/out/01_use_cases.png) | ![](examples/out/02_ssd_borrow.png) | ![](examples/out/03_classes.png) |

## What it gives the agent

- **Rules**: two notation profiles — `gi` (default: strict UML plus the conventions of French
  computer engineering courses) and `standard` (plain OMG UML 2.5) — and a house style for
  layout (grid, spacing, no crossings, black on white).
- **A generator** (`scripts/dio.py`, `seqdsl.py`, `actdsl.py`): diagrams described in Python with
  measured text, draw.io-accurate edge routing, precise label placement, overlap checks.
- **A linter** for any `.drawio` file, generated or hand-made.
- **Safe editing**: hand-edited files are never overwritten; `drawio_io.py` edits them cell by cell.
- **Export** via draw.io desktop CLI, or offline via headless Chrome + the draw.io viewer.

## Install

**Claude Code** (plugin, updates through `/plugin`):

```
/plugin install uml-drawio --marketplace Chris-Manuelpipo/uml-drawio
```

On Claude Code versions without that one-step form:

```
/plugin marketplace add Chris-Manuelpipo/uml-drawio
/plugin install uml-drawio@uml-drawio
```

**Any agent that reads Agent Skills** (Claude Code, Codex, Cursor, Gemini CLI…), with the
[`skills`](https://github.com/vercel-labs/skills) installer:

```bash
npx skills add Chris-Manuelpipo/uml-drawio
```

**By hand**: copy or symlink `skills/uml-drawio` into your agent's skills folder
(`~/.claude/skills/`, `~/.codex/skills/`, …), or point to `skills/uml-drawio/SKILL.md`
from your project's `AGENTS.md`.

```bash
git clone https://github.com/Chris-Manuelpipo/uml-drawio ~/uml-drawio
ln -s ~/uml-drawio/skills/uml-drawio ~/.claude/skills/uml-drawio
```

### Requirements

Python 3.8+ with Pillow, Liberation Sans or Arial fonts, and an export engine:
[draw.io desktop](https://github.com/jgraph/drawio-desktop) (recommended) or Chrome/Chromium
plus the VS Code extension `hediet.vscode-drawio`. Check them, with install hints for your OS:

```bash
python3 skills/uml-drawio/scripts/check.py
```

### Choose the profile

Add one line to the project's `AGENTS.md` or `CLAUDE.md` (the agent asks and writes it if missing):

```
UML profile: gi
```

## Try it

```bash
S=skills/uml-drawio/scripts
python3 $S/generate.py examples/library.py -o examples/out
python3 $S/lint.py examples/out
python3 $S/export.py examples/out -f png
```

## License

MIT
