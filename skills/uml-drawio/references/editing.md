# Editing an existing .drawio file

## Rule

Once the user has opened and saved a diagram in draw.io, **the file is the source of truth**.
Regenerating it would destroy their manual layout. `generate.py` keeps the SHA-256 of what it
wrote in `<out>/.uml-drawio.json` and skips any file that changed since (`--force` overrides —
only with the user's explicit agreement).

## Workflow

1. `python3 scripts/drawio_io.py list FILE` — one line per cell: id, shape, geometry
   (x,y,w,h relative to the parent), parent, text. Edges show `source->target`.
2. Change only what is needed:
   - text: `set FILE ID --value 'New text'` (draw.io HTML: `<br>` for a line break,
     `<u>…</u>` to underline, `&lt;` for `<`);
   - position / size: `set FILE ID --move dx,dy` or `--geom x,y,w,h` (keep multiples of 10);
   - style: `set FILE ID --style dashed=1 endArrow=open --unstyle shadow`;
   - removal: `delete FILE ID` (also removes its children and attached edges).
3. Adding a shape or an edge: copy the XML of a similar cell in the same file (same style,
   new unique id, correct `parent`, edges with `source` and `target`) rather than inventing a
   style. A new shape must not overlap; move neighbours if needed and keep spacing even.
4. `lint.py FILE`, export a PNG, look at it.

Compressed files (`<diagram>` containing base64 text) are decompressed automatically and written
back as plain XML, which draw.io reads fine. `drawio_io.py decompress FILE` does only that.

## draw.io pitfalls

- An edge waypoint is a **corner** of the orthogonal route, not a point the line goes through.
- Edge labels are children of the edge (`relative=1` geometry); move the edge, they follow.
- Shapes inside a container (class compartments, lane content, lifeline activations) have
  coordinates relative to their parent.
- Cube nodes rotated with `direction=south` need `anchorPointDirection=0`, otherwise
  connection points rotate with the shape.
- A sequence message must be attached to lifelines (`source`/`target`) or it will not follow
  them when they move; separators of `alt` fragments are plain lines and may float.
- `fontStyle` is a bit field: 1 bold, 2 italic, 4 underline (5 = bold + underline).
