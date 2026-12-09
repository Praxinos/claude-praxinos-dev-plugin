---
name: "create-ticket"
description: Write a feature ticket (GitHub issue, Markdown) in the Praxinos format, as two files: a concise ticket (Description, Visuels, Tâches) and its technical details (Contexte, Besoin, Proposition, Hors périmètre, Décisions).
argument-hint: "<feature to describe>"
disable-model-invocation: true
---

# Create a ticket

Write a ticket for the feature in `$ARGUMENTS`. When it is empty, use the feature discussed in the conversation; if there is none, ask the user what the ticket is about.

## Process

1. Gather the need from the arguments and the conversation. Inspect the code the feature touches, so the technical file names real classes, functions, and files.
2. List the open decisions (behavior choices, defaults, scope). Never write an open decision into a ticket: ask the user, in one batch of questions, then write the answers in.
3. Write the two files described below. Save them in the scratchpad directory, or where the user asks, named `ticket-<feature-slug>.md` and `ticket-<feature-slug>-technique.md`, with any SVG next to them as `ticket-<feature-slug>-<what>.svg`.
4. Give the user every path. When there is an SVG, tell the user to drag it into the GitHub issue and replace its relative link with the link GitHub inserts.

## Rules for both files

- Be concise.
- Write the body in French. Write option and UI names in English, exactly as the editor shows them (for example "Closing", "Line", "Filled", "Smoothing").
- Use Mermaid for diagrams: GitHub renders it.
- Keep diagrams short in height: lay flowcharts out left to right (`flowchart LR`, not `flowchart TD`).
- Draw any diagram Mermaid cannot express (a shape, a geometric construction, a UI layout) as an SVG file, and link it with `![<description>](<file>.svg)`.

## File 1: concise ticket

Sections, in this order:

1. `## Description`: the current behavior and its problem, then the requested behavior, in a few sentences.
2. `## Visuels`: diagrams of the behavior. An SVG sketch comparing the current and the requested result, and a Mermaid flowchart of the user-visible logic.
3. `## Tâches`: each task is one line with a checkbox and has checkbox sub-tasks. Tasks describe user-visible behavior, never architecture or class names, unless the ticket is explicitly an architectural refactor.
   - Group tasks by the UI element the user works with (a button, a context menu, a settings page), with that element's entries as sub-tasks. When an element changes kind, say so in its task, for example "Le bouton "+" ouvre un menu déroulant".
   - Name things by what the user sees in the editor ("présente dans le Color Selector"), not by internal concepts ("présente dans le document").
   - When several cases share a condition, make the condition a parent task and nest the variants under it instead of repeating it on each line.
   - Leave a blank line between top-level tasks.

No Tests section, no "Hors périmètre" section, and no technical recommendations. A bug found only by reading the code and never reproduced does not belong here: put it in the technical file or in a ticket of its own.

~~~~markdown
## Description
Aujourd'hui, <comportement actuel et problème>.

Ajouter <comportement demandé>.

## Visuels

![<actuel / demandé>](ticket-<feature-slug>-<what>.svg)

```mermaid
flowchart LR
    A[<action utilisateur>] --> B{<option>}
    B -- <valeur 1> --> C[<résultat>]
    B -- <valeur 2> --> D[<résultat>]
```

## Tâches

- [ ] <élément d'interface> <ce qui change>
  - [ ] « <entrée> » <comportement visible>
  - [ ] « <entrée> » <comportement visible>

- [ ] <comportement visible>
  - [ ] <cas>
  - [ ] <condition commune>
    - [ ] <variante 1> : <résultat>
    - [ ] <variante 2> : <résultat>
~~~~

## File 2: technical details

Wrap the whole file in a `<details>` block, with a blank line after `<summary>` and another before `</details>`. Sections, in this order:

1. `## Contexte`: how the code works today: classes, functions, and the path the data takes.
2. `## Besoin`: the technical need, when the concise ticket does not already state it.
3. `## Proposition`: the approach: techniques, formulas, code locations, and a Mermaid diagram of the code flow when it helps.
4. `## Hors périmètre`: what is left for later.
5. `## Décisions`: the decisions the user made while you prepared the ticket.

Never repeat what the concise ticket already says, diagrams included. Drop any section that would then be empty.

```markdown
<details>
<summary>Détails techniques</summary>

## Contexte

- `<Classe>::<Fonction>` <ce qu'elle fait aujourd'hui>.

## Proposition

1. **<Point>** : <technique, formule ou emplacement dans le code>.

## Hors périmètre

- <ce qui est remis à plus tard>.

## Décisions

- <décision prise par l'utilisateur>.

</details>
```
