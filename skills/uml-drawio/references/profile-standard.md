# Profile standard (OMG UML 2.5)

Plain UML 2.5, for users outside the GI conventions. Everything in `style.md` still applies.

- Diagram frame allowed and recommended: pentagon with the kind and name (`uc Library`,
  `sd Borrow a book`, `class Domain`). Use `Diagram(name, heading='sd Borrow a book', frame=True)`.
- Actors: stick figure for every actor, human or not; `«actor»` rectangle accepted for systems
  (`d.sys_actor(...)`). No barred head, no `«system»` keyword (not part of UML).
- Lifelines: `name:Type` or `:Type`; underlining is optional (it marks instances, as in UML 1.x).
  Actor names are written under the stick figure without a frame: `sequence(..., actor_box=False)`.
- System sequence diagram (usual definition of design courses, Gabay and Roques): it shows only
  the **primary actor(s)** and the system (`:System`) as a black box.
  - **Secondary actors** (`:Kernel`, `:StockSpare`, `:Notification service`…) never appear in it:
    they belong to the use case diagram and to the technical sequence diagrams. A system actor
    appears only when it is the primary actor, placed left of the system.
  - The system's replies to the primary actor stay; the exchanges between the system and a
    secondary actor are removed.
  - No `ref` fragment pointing to another use case: describe the linked case in the system's reply.
  - `sequence(..., kind='system')` refuses secondary actors; `lint.py --profile standard` reports
    them as errors (name starting with `ssd`, or a `:System` lifeline).
- Context diagrams are not a UML diagram kind: draw them as a use case diagram with the system
  as one boundary, or ask the user.
- Use cases: `«include»` / `«extend»` only where the model needs them; authentication is often
  a precondition rather than an included use case.
- Keywords: only those defined by UML 2.5 and its standard profile (`lint.py --profile standard`
  checks this).
