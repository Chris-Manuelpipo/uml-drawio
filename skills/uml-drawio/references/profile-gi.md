# Profile GI (default)

Strict UML, plus the conventions taught in French computer engineering courses ("génie
informatique"). Where GI departs from OMG UML 2.5, it is marked **(GI)**. Apply every rule; check
them all before delivering.

## Everywhere

- Black on white, native draw.io UML shapes, fully editable. No colour, no shadow, no legend.
- **(GI)** No diagram frame (no `uc`, `sd`, `class`… pentagon around the diagram). Combined
  fragments (`alt`, `opt`, `loop`, `ref`…) inside sequence diagrams are of course kept.
- Human actor: stick figure.
- **(GI)** System actor (another system, a device, an external service): either
  - a stick figure whose **head is crossed by a horizontal bar** (default) — `d.actor(..., system=True)`,
    sequence lifeline type `'sys_actor'`;
  - or, outside sequence diagrams only, a stick figure with the keyword **«system»** written under
    it — `d.actor(..., system='keyword')`.
  Use one style only within a diagram. Never an «actor» rectangle.
- No invented stereotype or keyword. Only standard ones (`«include»`, `«extend»`, `«interface»`,
  `«import»`, `«create»`…) plus **(GI)** `«system»` for system actors. To point to an element
  shown elsewhere, use a qualified name `Package::Class`, never something like `«see 1/3»`.
- Short notes only when they carry information the notation cannot express.

## Context diagram

- **(GI)** Only the system (one box) and its actors, each linked to it by a plain line.
  **No multiplicities**, no messages.

## Use case diagram

- Primary actors (humans, including the administrator) on the **left**; secondary actors
  (systems) on the **right**, never at the bottom.
- Keep the system boundary compact: not too tall, not too long; spread use cases in columns.
- **(GI)** Every use case triggered by a human actor `«include»`s the authentication use case
  ("S'authentifier" / "Log in"), unless the user decides otherwise.
- A use case is a goal of the actor, not a step of an internal process. No "Time" actor:
  something triggered by time belongs to the system.
- Generalisation between actors (e.g. Administrator → Reader) with a hollow triangle.

- Each use case has a textual description in the course format (Objectif, Acteurs concernés,
  Pré-conditions, Scénario nominal, Scénario(s) alternatif(s), Post-conditions): see
  [use-case-descriptions.md](use-case-descriptions.md).

## Sequence diagrams (system and technical)

- **(GI)** Every lifeline, actors included, is named `:Name` and **underlined**
  (`:Reader`, `:System`). The sequence DSL does it automatically.
- **(GI)** A message that is a **method call** is written in **camelCase with parentheses**:
  `submitCredentials()`, `login(id, pwd)`, `trouverCompte(id)`. Messages between software objects
  (interface → controller → business objects) are always method calls. A message from or to an
  actor, or a self message describing an internal action of the system in a system sequence
  ("ignorer le doublon"), may stay a short sentence when it is not a method. Replies
  (dashed) carry the returned value or a short text. `lint.py` checks object-to-object messages
  and any label that looks like a call (`Login()`, `find_id()`).
- **(GI)** In sequence diagrams a system actor always has the **barred head**: «system» never
  appears in a sequence diagram (lifeline type `'sys_actor'`).
- **(GI)** Under an actor's stick figure (human or system), the name sits in a **rectangle**
  right below the feet, like an object box. `sequence(..., actor_box=True)` (default) does it;
  in draw.io it is the label frame of the lifeline (`labelBorderColor`), so it follows renaming.
- **(GI)** System sequence diagram: the system is one black box named `:System` (`:Système`).
- System sequence diagram (usual definition of design courses, Gabay and Roques): it shows only
  the **primary actor(s)** and the system, `:System` (`:Système`), as a black box.
  - **Secondary actors** (`:Kernel`, `:StockSpare`, `:Service de notification`…) never appear in
    it: they belong to the use case diagram and to the technical sequence diagrams. A system actor
    appears only when it is the primary actor (e.g. a gateway that starts the use case), placed
    left of the system.
  - The system's replies to the primary actor stay; the exchanges between the system and a
    secondary actor are removed.
  - No `ref` fragment pointing to another use case: describe the linked case in the system's reply.
  - `sequence(..., kind='system')` refuses secondary actors; `lint.py` reports them as errors in
    any system sequence diagram (name starting with `ssd`, or a `:System` lifeline).
- Replies dashed with an open arrow; synchronous calls with a filled arrow; asynchronous calls
  with an open arrow. Activation bars on the receiver.
- **(GI)** Activation bars are **short**: a bar covers one processing. It opens with the call that
  starts it and closes as soon as the reply is sent or the last action is done; between two
  processings, messages leave the plain lifeline. A bar runs from the first message to the end only
  if the object really is busy all along (it waits for the reply of a synchronous call it made).
- **(GI)** An action of the system on itself (self message: `rechercher()`, `calculerMontant()`)
  is a loop that leaves at the **top** of its activation bar and comes back at the **bottom**.
  Right after the call that triggers it, the loop starts at the level of that call; the reply then
  leaves from the bottom of the bar. In the middle of a bar busy with other calls, the action gets
  its own nested bar, which the loop spans from top to bottom. `('self', …)` does all of this:
  never wrap it in extra `act` / `deact`.

## Technical sequence diagrams (GI)

- Never a database lifeline (PostgreSQL…), nor technical objects such as a browser or a
  monitoring tool.
- Order, left to right: the actor, **immediately** the interface (`:LoginInterface`), then the
  controller, then the business objects.
- Business objects are named after the database tables (`:Node`, `:Measure`…). They are reached
  only through the controller (or a data-access API), which bridges interface and objects.
- Keep design class diagrams consistent with these objects (same interface, controller and
  entity classes, same operations).

## Class diagrams

- Multiplicities at both ends of every association; association name with its reading
  direction (`makes ▸`).
- Attributes `name : Type`, operations `name(params) : Type`; abstract names in italics.
- Each relationship drawn once, orthogonal or straight, no crossing.
