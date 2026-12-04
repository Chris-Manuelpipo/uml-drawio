# Use case textual descriptions

UML defines no format for them; this is the template of French "conception des systèmes
d'information" courses (after Gabay, *UML 2 Analyse et conception*, and Roques). Write one sheet
per use case **before** drawing its system sequence and activity diagrams: those diagrams are
derived from the sheet and must tell exactly the same story.

## Template

Headings in the project's language. For a French project, use exactly these headings, in this
order (they are what teachers expect):

```
Cas d'utilisation : <name, identical to the use case diagram>
Objectif : <one sentence: what the primary actor wants to obtain>
Acteurs concernés : <primary actor> (principal) ; <secondary actors> (secondaires)
Pré-conditions : <what must be true before it starts>
Scénario nominal :
  1. L'<acteur> ...
  2. Le système ...
  ...
Scénario(s) alternatif(s) :
  A1. <title> — déclenché à l'étape n.
      1. Le système ...
      2. ...
      Le scénario reprend à l'étape m.   |   Le cas d'utilisation se termine.
Post-conditions : <what is true at the end>
```

The sheet may name secondary actors, in "Acteurs concernés" and in the steps ("Le système
transmet la demande au service de notification"); the system sequence diagram keeps none of them
(see below).

English headings: Use case, Goal, Actors, Preconditions, Main success scenario, Alternative
flows, Postconditions. Profile `standard` may add a separate "Exception flows" (E1, E2…) section
for flows that end without reaching the goal; profile `gi` keeps them among the alternatives
unless the user asks otherwise.

## Rules

1. **One sentence, one action, explicit subject**: "L'assureur saisit…", "Le système vérifie…".
   Steps alternate actor and system; number them 1, 2, 3…
2. **The system is a black box**: no database, table, query, class or method name in the sheet
   (operation names such as `lancerRemboursement(idAssuré)` belong in the sequence diagrams).
3. **No user-interface detail**: "L'assureur demande l'enregistrement d'un médecin", not
   "clique sur l'onglet"; no form or screen names.
4. **Same vocabulary as the diagram**: the use case name, actor names and business terms are
   identical everywhere (sheet, use case diagram, sequences, activities, classes).
5. **Actors are external**: the system is never listed among "Acteurs concernés"; a
   precondition ("l'assureur est authentifié") is never written in the actors field.
6. **Authentication is either a precondition or an «include», never a step**: do not start the
   nominal scenario with "L'utilisateur se connecte".
7. **Every alternative says where it starts and how it ends**: "déclenché à l'étape n", then
   "reprend à l'étape m" or "le cas d'utilisation se termine". No "behaviour not detailed".
8. **Alternatives stay inside the system**: "the doctor phones the insurance office" is not a
   flow of the system; model it as a precondition or another use case.
9. **«include» / «extend» appear as steps**: "Le cas d'utilisation « Imprimer la facture » est
   exécuté." (include) or as an alternative at the extension point (extend).
10. **Postconditions are verifiable states** ("le médecin est enregistré avec son type"), one per
    outcome if the case can end in several ways.

## From the sheet to the diagrams

- **System sequence diagram**: the primary actor(s) and `:System` only, whatever secondary actors
  the sheet names: steps between the system and a secondary actor stay inside the black box, and
  what the primary actor learns of them goes in the system's reply. One message per actor step (a
  short sentence, or a method in camelCase with parentheses when it is one), one reply per system
  answer; the nominal scenario is the main line; alternatives become `alt` / `opt` fragments,
  loops back to an earlier step become `loop`. No `ref` to another use case: an «include»d case is
  described in the system's reply.
- **Activity diagram**: one action per step, in the swimlane of its subject (actor or system);
  each "déclenché à l'étape n" becomes a decision after that action, with guards taken from the
  alternative titles.
- Check consistency after any change: a step added to the sheet must appear in both diagrams.

## Example (profile gi, French project)

```
Cas d'utilisation : Enregistrer un médecin
Objectif : Ajouter un médecin, généraliste ou spécialiste, à la liste des médecins reconnus.
Acteurs concernés : Assureur (principal).
Pré-conditions : L'assureur est authentifié.
Scénario nominal :
  1. L'assureur demande l'enregistrement d'un nouveau médecin.
  2. Le système demande les informations du médecin.
  3. L'assureur saisit le nom, le prénom, le matricule et le type (généraliste ou spécialiste,
     avec son domaine).
  4. Le système vérifie les informations.
  5. Le système vérifie que le matricule n'est pas déjà enregistré.
  6. Le système enregistre le médecin et confirme l'enregistrement.
Scénarios alternatifs :
  A1. Informations invalides — déclenché à l'étape 4.
      1. Le système indique les champs à corriger.
      Le scénario reprend à l'étape 3.
  A2. Médecin déjà enregistré — déclenché à l'étape 5.
      1. Le système signale que ce matricule existe déjà.
      Le cas d'utilisation se termine sans enregistrement.
Post-conditions : Le médecin est enregistré avec son type (succès) ; aucun médecin n'est ajouté (A2).
```

## Review checklist

- Every use case of the diagram has a sheet, with the same name.
- No method name, table, screen, button or form in any step.
- The system is not an actor; authentication is not a step.
- Every alternative has a start step and an ending.
- The system sequence and activity diagrams follow the sheet step by step.
- The system sequence diagram shows only the primary actor(s) and the system: no secondary actor,
  no `ref` to another use case.
