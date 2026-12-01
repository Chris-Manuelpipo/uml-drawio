# House style (both profiles)

The goal: a diagram that looks carefully drawn by a person, not generated. Reviewers reject
diagrams that "look like AI": crowded, misaligned, diagonal spaghetti, decorative colours.

## Look

- Helvetica 12 (edge labels 11), black strokes, white fills, 1 px lines.
- Native draw.io UML shapes only (`umlActor`, `umlLifeline`, `umlFrame`, `swimlane` classes,
  `ellipse` use cases…) so the user can edit them with the mouse.
- Keywords with real guillemets `«include»`, never `<<include>>`.

## Layout

- Everything on a 10 px grid; equal spacing between similar elements; align centres in rows and
  columns.
- Leave room: at least 40 px between shapes, 20 px between a label and any line.
- Edges orthogonal or straight; **no crossing** of edges, and never an edge through a shape.
  Prefer horizontal/vertical segments; a diagonal is acceptable only for actor–use case links
  and «include» fans.
- Labels (multiplicities, roles, association names, guards, keywords) never touch a line or
  another label. Multiplicities sit at the ends, on the same side for both ends.
- Read left to right, top to bottom: initiators on the left, systems/servers on the right.
- Keep a diagram readable on an A4 page: split large ones (one diagram per package or per
  use case) rather than shrinking text.

## Review checklist (look at the PNG)

1. Any label touching a line or another label?
2. Any crossing, or a line passing behind a shape?
3. Could a diagonal edge be made straight by aligning its two ends?
4. Uneven gaps, cramped corner, large empty area?
5. Every rule of the profile respected (actors, names, keywords, frame)?
6. Text identical to the project's vocabulary (no translation, no paraphrase)?
