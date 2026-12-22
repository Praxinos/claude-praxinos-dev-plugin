# claude-praxinos-dev-plugin

A Claude Code plugin containing all shared Praxinos skills for development.

## Skills

| Skill | When it applies |
| --- | --- |
| `change-workflow` | Planning a UE code change and writing its final report: module inspection, Mermaid diagrams of the behavior, planned integration tests, report contents. |
| `cpp-style` | Writing or editing Unreal C++: no `auto`, repeated evaluations stored once, member and include order, Doxygen syntax and location. |
| `build-and-test` | After editing UE C++ or when asked to compile or test: no-log build, rebuild with log on failure, game target build for runtime code, running automation tests in the Editor and runtime tests in a cooked client, recording blockers. |
| `automation-test-quality` | Writing, reviewing, or deleting UE automation tests (`*Tests.cpp`): test kinds (Core first, then Undo, Assets, Driven) with their folders and file names, runtime tests, one behavior per test, assertions that catch a real regression, independent oracles, explicit skips, isolated global state. |
| `create-ticket` | Only when called with `/create-ticket <feature>`: writes a GitHub feature ticket as two Markdown files, a concise ticket (Description, Visuels, Tâches) and its technical details. |

## Install

In Claude Code:

```
/plugin marketplace add Praxinos/claude-praxinos-dev-plugin
/plugin install praxinos-dev@praxinos
```

The skills are then available as `praxinos-dev:change-workflow`, `praxinos-dev:cpp-style`, `praxinos-dev:build-and-test` and `praxinos-dev:automation-test-quality`.

A `SessionStart` hook (`hooks/session-context.md`) also gives every session the rules that must apply before any skill loads, such as the diagram rule, and says when to load each skill.

## Automation test checks

The rules of `automation-test-quality` are backed by two checks.

| Check | What it covers | When it runs |
| --- | --- | --- |
| `scripts/check_automation_tests.py` | What a script can decide: folder and name of the test files, no transaction in a Core test, no asset on disk outside an Assets test, the sandbox, the `ClientContext` flag of a runtime test, the access of the tests to non-public code (nested class `FTest`, wrappers). | Through the hooks of the plugin: after each `Write` or `Edit` (violations of the file), and each time Claude finishes a reply (violations of the files changed since the previous reply). By hand or in a pre-commit hook: see below. |
| `automation-test-reviewer` agent | The rules that need judgment: does each assertion catch a regression, one behavior per test, independent oracle, isolated global state. Read-only. | Claude dispatches it on the tests it added or changed in substance, before it reports the work as done. When test files changed, a `Stop` hook reminds it once. |

The script needs Python 3.8 or later on the `PATH` (`python`, `python3` or `py`). Without it the hooks do nothing.

Run it from the project repository, with the full path of the script:

```
python <plugin folder>/scripts/check_automation_tests.py Source                    # a folder or files
python <plugin folder>/scripts/check_automation_tests.py --changed                 # the files that differ from HEAD
python <plugin folder>/scripts/check_automation_tests.py --staged                  # in a git pre-commit hook
```

An installed plugin is under `~/.claude/plugins/cache/praxinos/praxinos-dev/<version>/`, a path that changes with each version: for a pre-commit hook, copy the script into the project or point to a clone. `--staged` reads the staged files as they are in the working tree.

It exits with 1 when it finds a violation.

To pick up new versions: `/plugin marketplace update praxinos`.

## Companion plugins

Epic plugins that complement `praxinos-dev`. The code-style plugins also enforce rules that `cpp-style` relies on (Epic coding standard details, hoisted container types, doc comments on every declaration).

### Code style

| Plugin | Purpose | Examples |
| --- | --- | --- |
| `code-style-core` | Language-neutral rules: one responsibility per class, every function documented, one call per line. Provides the review commands. | `/review-pass`, `/style-pass Source/MyModule`, `/architecture-pass` |
| `code-style-cpp` | C++ form of those rules (Allman braces, `nullptr`, explicit lambda return types) and a linter run on every edited file. | Automatic on every `.h` or `.cpp` edit |
| `code-style-cpp-unreal` | Unreal-specific rules: `UE_LOGF_FUNC`, `TConstArrayView`, `FStringView`, `Super` call order, `TObjectPtr`. | Automatic on Unreal C++ code |

### Git and pull requests

| Plugin | Purpose | Examples |
| --- | --- | --- |
| `conventional-commits-helper` | Generates and validates commit messages, PR titles and descriptions in Epic's conventional format. | "commit my changes", "create a PR", "validate PR format" |

### Unreal Engine

| Plugin | Purpose | Examples |
| --- | --- | --- |
| `ecabridge` | Drives the open Unreal Editor: actors, Blueprints, widgets, materials, Niagara. The editor must be running. | "Create a PointLight above the player" |
| `ue-asset-tools` | Inspects and modifies `.uasset` files without opening the editor: references, properties, duplication, deletion. | "What references M_Base?", "Set bCastShadow to false on all SM_Rock_*" |
| `ue-deprecate-code` | Guide for deprecating UE code: `UE_DEPRECATED`, CoreRedirects, two-version retention rule. | "Rename this UPROPERTY and keep compatibility" |
| `ue-python-api` | Searches classes and methods in Unreal's Python API. | "How do I list the assets in a folder in Python?" |
| `ue-utrace-tools` | Analyzes `.utrace` performance traces: hitches, memory, network, comparisons, reports. | "Analyze this trace, what's slow?", "Compare these two traces" |
| `slate-widget-toolkit` | Creates, modifies, tests and converts (UMG to Slate) editor Slate widgets. | "Add a toolbar button that opens our settings", "Convert WBP_Toolbar to Slate" |
| `eca-code-analyzer-documenter` | Analyzes a UE C++ class (methods, properties, features) and generates its documentation. | "Document UMyComponent" |
| `epic-developer-assistant` | Asks Epic's developer assistant about Unreal, Verse and UEFN. | "How does RPC replication work?" |

### Productivity and cost

| Plugin | Purpose | Examples |
| --- | --- | --- |
| `ai-cost-advisor` | Audits Claude usage and recommends savings. | `/cost-audit` |
| `skill-starter-pack` | Epic-standard writing, expert briefings, session handoffs, inbox triage, Google Docs editing. | "Brief me on Nanite", "handoff" |
| `personal-assistant-setup` | Sets Claude up as a personal assistant: projects, work journal, sourced research. | "Research X", "new work item" |

## Add or change a skill

1. Create or edit `skills/<skill-name>/SKILL.md` (YAML frontmatter with `name` and `description`, then the instructions).
2. Bump `version` in `.claude-plugin/plugin.json`.
3. Run `claude plugin validate .` and open a pull request.
