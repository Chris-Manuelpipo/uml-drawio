# Generator API (scripts/dio.py, seqdsl.py, actdsl.py)

A description file imports the library and registers functions decorated with `@diagram`;
`generate.py` runs them. Units are pixels; keep coordinates on the 10 px grid.
Full example: `examples/library.py` (use cases, system sequence, classes).

```python
from dio import *                 # Diagram, diagram, edge styles (ASSOC, GEN, DEP…)
from seqdsl import sequence       # sequence diagrams
from actdsl import Act            # activity diagrams with swimlanes

@diagram
def d_03_classes():               # function name is free; it must start with d_
    d = Diagram('03_classes')     # file name: 03_classes.drawio
    ...
    return d
```

## Diagram

`Diagram(name, heading='', frame=False)` — `frame=True` draws a UML frame with `heading`
(e.g. `'sd Borrow'`): standard profile only.

Every shape method returns an id. Geometry helpers: `d.abs[id]` → `(x, y, w, h)` absolute,
`d.right(id)`, `d.bottom(id)`, `d.cx(id)`, `d.cy(id)`, `d.move(id, x, y)`,
`d.side(id, 'L'|'R'|'T'|'B', v)` → connection point on that side at absolute coordinate `v`
(use it to make an edge perfectly horizontal or vertical between shapes of different sizes).

### Shapes

| Method | Notes |
|---|---|
| `actor(label, x, y, label_top=False, system=False)` | 30×60 stick figure at (x, y). `system=True` barred head, `'keyword'` «system» under it (never in sequence diagrams) |
| `sys_actor(label, x, y, w=None, h=50)` | «actor» rectangle (standard profile only) |
| `usecase(label, cx, cy, w=200, h=60, ext=None)` | centred ellipse; `ext` = extension points text |
| `boundary(label, x, y, w, h)` | system boundary (title top centre, bold) |
| `klass(name, x, y, attrs=None, ops=None, stereo=None, abstract=False, w=None, obj=False)` | class; `attrs`/`ops` lists of strings; `obj=True` object (underlined name) |
| `package(name, x, y, w, h, leaf=False)` | package with tab |
| `state(name, x, y, w=None, internal=None, h=None)` | rounded state; `internal` = `entry / …` lines |
| `composite(name, x, y, w, h)` | composite state (container) |
| `initial(cx, cy)`, `final(cx, cy)`, `flowfinal(cx, cy)` | pseudo-states / final nodes |
| `choice(cx, cy, size=24, label=None)` | decision / merge diamond |
| `bar(cx, cy, w=120, horizontal=True)` | fork / join |
| `action(text, cx, y, w=None, h=None)` | activity action |
| `lane(name, x, y, w, h)` | swimlane (partition) |
| `component(name, x, y, w=None, h=60, container=False)`, `iface(name, cx, cy)` | components, lollipop interface |
| `node(name, x, y, w, h, stereo='device')`, `artifact(name, x, y)` | deployment |
| `note(text, x, y, w=None, h=None)`, `text(value, x, y)`, `box(html, x, y, w, h)` | misc |

Most shapes accept `parent=id` to nest them (coordinates stay absolute in the API).

### Edges

`edge(s, t, style, value='', exit=None, entry=None, route='straight', via=None, pts=None)`

- `style`: `ASSOC` (plain line), `NAV` (navigable), `GEN` (generalisation), `REAL`
  (realisation), `DEP` (dependency, also «include»/«extend»), `COMP` / `AGREG` (diamond at the
  source), `FLOW` (activity/state flow), `NOTELINK`.
- `exit` / `entry`: `'L' 'R' 'T' 'B'`, a fraction `(fx, fy)` of the shape, or `d.side(...)`.
- `route`: `'straight'`; `'orth'` (L or Z shape, `via` = position of the middle segment);
  `'poly'` with `pts=[(x, y), …]` explicit corners.
- `end_label(eid, 's'|'t', text, side='a'|'b')` — multiplicity / role near an end.
- `aname(eid, text, seg=None, side='a'|'b', dist=4, at=0.5)` — association name, guard or
  keyword along the edge; increase `dist` on diagonals so the label does not touch the line.

`d.lint()` returns overlaps and edges crossing shapes (run by `generate.py`).

## Sequence diagrams — `sequence(name, lifelines, script, kind=None)`

```python
sequence('05_login', [('R', ':Reader', 'actor'), ('I', ':LoginInterface', 'obj'),
                      ('C', ':AccountController', 'obj'), ('A', ':Account', 'obj')], [
    ('m', 'R', 'I', 'submitCredentials()'), ('act', 'I'),
    ('m', 'I', 'C', 'login(id, pwd)'), ('act', 'C'),
    ('m', 'C', 'A', 'find(id)'), ('r', 'A', 'C', 'account'),
    ('alt', '[valid]'), ('r', 'C', 'I', 'session'),
    ('else', '[invalid]'), ('r', 'C', 'I', 'error'), ('end',),
    ('deact', 'C'), ('r', 'I', 'R', 'Home page'), ('deact', 'I'),
], kind='technical')
```

Lifeline types: `'actor'`, `'sys_actor'` (system actor, barred head), `'obj'`. No «system»
keyword in sequence diagrams.

> **Warning — system sequence diagrams.** There, `'sys_actor'` (and its old alias
> `'sys_actor_kw'`) is a secondary actor: a system sequence diagram shows only the primary
> actor(s) and the system as a black box. Use these types in technical sequence diagrams; in a
> system sequence diagram a system actor is accepted only as the primary actor, placed before the
> system.

Check rule: `kind='system'` makes `sequence()` raise a `ValueError` naming every secondary actor;
`kind='technical'` leaves the lifelines free; `kind=None` (default) means `'system'` when the name
starts with `ssd` (after an optional number prefix such as `04a_`) or a lifeline is named
`:System` / `:Système`. `lint.py` applies the same rule to any `.drawio` file, in both profiles.

Names are underlined automatically. `actor_box=True` (default, profile gi) frames actor names
with a rectangle under the stick figure; pass `False` for profile standard. Instructions: `m` sync, `as` async, `r` reply, `self`, `new` (creation), `found`,
`act` / `deact`, `alt` / `opt` / `loop` + `else` + `end`, `ref` (text, from, to). Gaps between
lifelines adapt to the labels.

Activation bars: `act` right after the call that starts a processing, `deact` as soon as it is
over (short bars). `('self', a, label)` is an action of `a` on itself and manages its own bar:
the loop leaves at the top of the bar and comes back at the bottom. Placed right after the call
that triggers it, it starts at the level of that call; a message sent back to the left right after
it leaves from the bottom of the bar; in the middle of a busy bar it gets a nested bar.

```python
('m', 'A', 'S', 'envoyerInformations()'), ('act', 'S'),
('self', 'S', 'rechercher()'), ('deact', 'S'),          # loop from the top to the bottom of the bar
('alt', '[champs corrects]'),
('self', 'S', 'enregistrerMedecin()'),                  # bar of its own
('r', 'S', 'A', 'Enregistrement OK'),                   # leaves from the bottom of that bar
('else', '[champs incorrects]'), ('r', 'S', 'A', 'Erreur'), ('end',),
```

## Activity diagrams — `Act(name, lanes, cols)`

```python
a = Act('06_borrow', lanes=[('Member', 240), ('System', 300)],
        cols={'M': 160, 'S': 430})            # x of column centres
a.start('i', 'M', 0)                          # key, column, row
a.act('ask', 'Ask for a book', 'M', 1)
a.act('check', 'Check availability', 'S', 2)
a.dec('d', 'S', 3)
a.act('lend', 'Record the loan', 'S', 4)
a.end('f', 'S', 5)                            # also a.fend() flow final, a.bar() fork/join
a.flow('i', 'ask'); a.flow('ask', 'check', ex='R', en='T'); a.flow('check', 'd')
a.flow('d', 'lend', g='[available]'); a.flow('lend', 'f')
a.back('d', 'ask', x=60, g='[else]', ex='L', en='L')   # upward flow via a corridor at x
d = a.finish()                                # returns the Diagram
```
