---
name: "change-workflow"
description: Use when planning a UE code change and when writing its final report: inspect the module first, show a Mermaid diagram of the behavior, plan its integration test, report build and test results.
---

# Praxinos change workflow

Apply to every change of UE5 project, plugin, or engine code, including C# build tooling.

## 1. Inspect

Before planning, inspect the affected module, its build configuration (`*.Build.cs`), nearby tests, and the engine version.

## 2. Plan

- Show the plan to the user with at least one Mermaid diagram of the behavior as it will be after the change. See *Diagrams*.
- List the integration test planned for each behavior the change creates or modifies:
  - It exercises the interaction between the affected UE components or systems, including a failure or boundary path when relevant.
  - It uses the project's established test framework; otherwise an appropriate UE Automation, Functional, or feature test.
  - It is discoverable, independent of prior Editor or game state, and cleans up the resources it creates.
  - A test that only duplicates a helper's implementation does not count.
  - Write and review it with the `automation-test-quality` skill.
- For a purely mechanical change with no behavior, say why no integration test can meaningfully be added.

## 3. Implement and verify

Write the code with the `cpp-style` skill, then compile and run the tests with the `build-and-test` skill.

## 4. Report

In the final report, state:

- The code and test changed.
- A Mermaid diagram of the behavior after the change.
- The build target and result. When the change touches runtime code, the game target and its result as well.
- The integration test name and result. For a runtime test, the result of its run in the cooked client.
- The review of the automation tests added or changed: the findings applied, and those left with the reason.
- Remaining failures or blockers, precisely.

## Diagrams

- Put the diagram in the reply to the user, as a `mermaid` code block.
- Choose the type for what changes: sequence diagram for call flows, class diagram for ownership and structure, flowchart for state or decisions.
- Show only the classes and calls the change touches, plus the callers that make them understandable.
- Draw any diagram Mermaid cannot express (a shape, a geometric construction, a UI layout) as an SVG file, and give the user its path.
- A purely mechanical change with no behavior says so instead of drawing a diagram.
