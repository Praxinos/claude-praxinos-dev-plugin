---
name: "automation-test-quality"
description: Apply when writing, reviewing, auditing, or deleting Unreal Engine automation tests (`*_Tests.cpp`, `*Tests.cpp`, `IMPLEMENT_SIMPLE_AUTOMATION_TEST`, `BEGIN_DEFINE_SPEC`, `Private/Tests/`), or the access of the tests to non-public production code (nested class `FTest`). Sets the test kinds (Core first, then Undo, Assets, Driven), their folders and file names. Keep only tests whose assertions catch a real regression, one behavior per test, with an independent oracle and isolated global state.
---

# Automation Test Quality Skill

Apply these rules to every UE automation test you add, change, review, or remove. A test earns its place by failing on a regression that matters. A test that only restates the code, passes trivially, or hides a skip has a cost and gives no protection, so delete it or rewrite it.

The examples come from the Odyssey plugin. They illustrate rules that apply to any Praxinos module.

## Test kinds and file layout

Each test belongs to one kind. The kind sets its folder under the module's `Private/Tests/` and its file name. `{Module}` is the module name, `{Category}` the group of behaviors the file tests.

| Kind | What the tests need | Folder | File name |
| --- | --- | --- | --- |
| Core | Only the base features: no undo, no asset on disk, no UI driving | `Tests/Core` | `{Module}Core_{Category}_Tests.cpp` |
| Undo | Undo, redo or transactions | `Tests/Undo` | `{Module}Undo_{Category}_Tests.cpp` |
| Assets | Real assets created on disk | `Tests/Assets` | `{Module}Assets_{Category}_Tests.cpp` |
| Driven | Real control of the interface: events injected in Slate | `Tests/Driven` | `{Module}Driven_{Category}_Tests.cpp` |

Every test file name ends with `_Tests.cpp`.

For example, in the `InteractiveStoryboardBoardEditor` module: `Private/Tests/Core/InteractiveStoryboardBoardEditorCore_Navigation_Tests.cpp` and `Private/Tests/Undo/InteractiveStoryboardBoardEditorUndo_Navigation_Tests.cpp`.

### Runtime tests

A test of behavior that exists only in the packaged game (cooked data, code under `#if !WITH_EDITOR`) is a runtime test.

- Guard its file with `#if WITH_DEV_AUTOMATION_TESTS && !WITH_EDITOR` and flag the test `EAutomationTestFlags::ClientContext`.
- Write a runtime test only for what the Editor cannot show. When the same behavior exists in the Editor, write the Core test.
- A fixture it loads is written by an Editor test of the kind Assets. Its skip message (rule 7) names that test and the arguments to give it.
- The Editor neither compiles nor runs it: build the game target and run it in a cooked client, as the `build-and-test` skill says.

### Core first

- When a behavior can be tested in several equivalent ways (Core, Undo, Assets, Driven...), write the Core test.
- Add an Undo, Assets, or Driven test only when it is really needed and brings something a Core test cannot.
- Core tests open no transaction. They create no asset on disk.

### Assets tests

- Create the assets in a sandbox folder of the module: `Saved/Automation/Tmp/{Module}Tests`, through a sandbox helper such as `FTestAssetSandbox`.
- Empty the folder at the start and at the end of each test, so that leftovers of a crashed run do no harm.
- Each module keeps its own asset fixtures in its TestUtils header (in the Interactive Storyboard modules: `FTestBoardAssets`, `FTestAssets`). Reuse them within the module instead of writing new ones in each test file.
- All test code stays in the `Tests` folders: no module is created only to share test code. A module that needs the sandbox helper gets its own copy in its `Tests` folder, adapted to its folder name.

### Access of the tests to non-public code

The production code gets no function, and no public section, for the tests only. A test reaches non-public code through wrappers which only forward the call.

**Private or protected members of a class**

- The production class gets one declaration, `class FTest;`, with a doc comment which says it is the access of the automation tests. It is the last line of the class, after the private attributes, under its own `public:`.
- A nested class can use every member of its owner: no `friend`, no member made public.
- `class FOwner::FTest` is defined in `Private/Tests/Access/{Module}TestAccess_{Owner}.h`, under `#if WITH_DEV_AUTOMATION_TESTS`.
- It holds one static wrapper for each function or member a test needs. A wrapper only forwards: it has no logic of its own.

```cpp
// NoteTrackEditor.h (production)
class FNoteTrackEditor
{
private:
    void OnNoteTextCommited( const FText& Text, ETextCommit::Type CommitType, UMovieSceneTrack* Track );

private:
    TWeakPtr<ISequencer> mSequencer;

public:
    /** Access of the automation tests to the non-public members, defined in Private/Tests/Access. */
    class FTest;
};
```

```cpp
// Private/Tests/Access/EposTracksEditorTestAccess_NoteTrackEditor.h
#if WITH_DEV_AUTOMATION_TESTS

/** Access of the automation tests to the non-public members of FNoteTrackEditor. */
class FNoteTrackEditor::FTest
{
public:
    /** Call the private FNoteTrackEditor::OnNoteTextCommited of the given track editor. */
    static void
    OnNoteTextCommited( FNoteTrackEditor& TrackEditor, const FText& Text, ETextCommit::Type CommitType, UMovieSceneTrack* Track )
    {
        TrackEditor.OnNoteTextCommited( Text, CommitType, Track );
    }
};

#endif // WITH_DEV_AUTOMATION_TESTS
```

**Functions which exist only in a `.cpp`** (static, anonymous namespace)

- Leave the function as it is: do not move it to a header, do not change its linkage.
- Declare a wrapper in a header of `Private/Tests/Access` (for example `{Module}TestAccess_CppOnly.h`), in the namespace of the module's test helpers.
- Define the wrapper at the bottom of the production `.cpp` which owns the function, under `#if WITH_DEV_AUTOMATION_TESTS`. This block includes the test header and nothing follows it.

```cpp
// Bottom of EposTracksToolbarHelpers.cpp (production)
#if WITH_DEV_AUTOMATION_TESTS

#include "Tests/Access/EposTracksEditorTestAccess_CppOnly.h"

namespace Odyssey::Epos::TracksEditorTests
{

void
CallTextCommited( const FText& NewText, ETextCommit::Type CommitType, TSharedRef<FString> CameraName, FSimpleDelegate OnTextCommit )
{
    ::TextCommited( NewText, CommitType, CameraName, OnTextCommit );
}

} // namespace Odyssey::Epos::TracksEditorTests

#endif // WITH_DEV_AUTOMATION_TESTS
```

**From another module**

- A wrapper called by the tests of another module is defined in the module which owns the code, and exported (`{MODULE}_API`).

## Rules

### 1. Every assertion names the code change that makes it fail

- Before keeping an assertion, name the change to the code under test that would make it fail.
- If no such change exists, or only a harmless refactor would, delete the assertion.
- Typical useless assertions:
  - a value compared with the value it was built from;
  - several getters over the same function asserted to agree;
  - a `TMap` `Add` followed by a `Find` of the same key.

### 2. One behavior per test

- Name each test `Module.Feature.Behavior`.
- An "and" in the name, or an unrelated scenario appended at the end, means a separate test.
- Shared setup goes in a helper, not in a chained scenario.

### 3. Do not restate declarations

- `UPROPERTY` specifiers, `RF_` flags, outers, owning packages, superclasses, and declaring classes are already written in the code. Asserting them repeats the declaration.
- Test their observable effect instead: the property is not saved, the object is not captured by undo.
- Exception: CoreRedirects and module type (`PKG_EditorOnly`). These guard back-compatibility and cooking, so assert them.

### 4. Use an independent oracle and compare the whole image

- Expected values are literals or an independent formula. They are never computed by the code under test.
- No `> 0`, no wide range: assert the exact expected value.
- Do not sample a single pixel when a full-image comparison is possible.

### 5. Test observable behavior, not private storage

- Do not reflect into private fields (`FindFProperty("Tiles")`) or count `Modify()` calls. Exception: a legacy property with no other access.
- Derive sizes from the code's constants (`GetTileSize()`), not from hard-coded copies.
- Never assert exact results of private tuning constants. For example, do not assert "exactly two composes" because `MaxTilesPerCompose` currently yields two.

### 6. Test at the lowest level that owns the logic

- Before adding a test, search for an existing test of the same behavior.
- Test the logic in the lowest component that owns it. Higher levels test only the wiring between components.

### 7. A skipped test says so

- A missing precondition must not return `true` with a warning that reads as a pass.
- When the precondition is expected to hold, fail with `AddError`.
- When it legitimately may not hold, make the skip unmistakable: `AddWarning` with a message prefixed `SKIPPED:` that says what is missing.

### 8. No wall-clock assertions

- Do not assert on elapsed time.
- To prove an operation does not block, hold it behind a gate and assert `IsReady() == false` before releasing the gate.

### 9. No benchmarks in functional tests

- Remove a measurement that nothing asserts.
- Move a measurement worth keeping to a dedicated stress or performance test.

### 10. Isolate global state

- Prefer injection or `TGuardValue` over mutating CDOs, the live session cache file, or `GEditor->Trans`.
- Take a baseline in the test and assert deltas from it. Never assert absolute counts on a global singleton.

### 11. A transitional test says when it dies

- A test that guards a temporary state names the change that removes it, for example `// Remove with FOdysseyRasterBlockEdit`.

### 12. Shared fixtures live in one header per module

- Put the module's shared fixtures in `Private/Tests/<Module>TestUtils.h`, plus a `.cpp` if needed.
- Do not copy-paste helpers between test files, and do not re-declare prototypes from another test `.cpp`.

### 13. Assert each condition separately

- `TestFalse(A && B)` passes when `A` never becomes true.
- Write one assertion per condition: `TestFalse(A)` and `TestFalse(B)`, or whatever each condition requires.

## Checks

Two checks back these rules. Apply the rules while you write: the checks come after.

### The checker script

`scripts/check_automation_tests.py`, in the plugin folder, reports as violations what a script can decide:

- the folder and the name of each test file;
- no transaction in a Core test, no asset on disk outside an Assets test, the sandbox in an Assets test. The helpers of the module's test headers that save assets or open transactions count;
- the `ClientContext` flag of a runtime test;
- the access of the tests to non-public code:
  - `class FTest;` is the last declaration of the class, in a public part, with a comment above it;
  - a nested class `FTest` is defined in a header of `Tests/Access`, named `{Module}TestAccess_{Owner}.h`, under `#if WITH_DEV_AUTOMATION_TESTS`;
  - a production `.cpp` includes a header of the `Tests` folder only in a `#if WITH_DEV_AUTOMATION_TESTS` block which ends the file;
  - no section and no function of a production header is marked "for the automation tests only" (the form `FTest` replaces).

It decides nothing about Core first or rules 1 to 13: the review covers them.

- The plugin runs it automatically:
  - after each `Write` or `Edit` of a source file: the violations of that file;
  - each time you finish a reply: the violations of the files changed since the previous reply.
- A file changed by a shell command or a script is seen only when you finish the reply. After you move or rewrite test files that way, run the checker yourself, from the repository: `python "<checker path>" --changed`. The session start message gives the checker path.
- Fix each violation. Leave one only when the fix is outside your task; tell the user which one and why.

### The review

The rules that need judgment (the kind of a test, Core first, rules 1 to 13) are reviewed by an agent that did not write the test.

- Dispatch the `praxinos-dev:automation-test-reviewer` agent on the tests you added or changed in substance, once they compile and pass, before you report the work as done or commit it.
- Give it the tests (file and test name) and the checker path, not whole files and not your conclusions.
- A test that was only moved, renamed or reformatted needs the checker, not the review.
- Tests written by a subagent or a workflow agent get the same review: the agent that receives their work dispatches it. If you are a subagent and cannot dispatch agents, list in your report the tests you added or changed as not reviewed.
- Apply each finding, or tell the user why you leave it. Settle a finding on an expected value by deriving the value again, never by pasting the value the failing test reported.
- After you apply findings, build and run the tests again (`build-and-test`).
- Review again, once, only the tests whose fix was a split, a new oracle or a deleted assertion. Do not dispatch a third review: apply what you agree with and report the rest to the user.
- When test files changed since the previous reply, the plugin reminds you of the review as you finish. It reminds once: answer it by a review, or by finishing when the tests need none.

## References

- [Epic's Automation Test Framework](https://dev.epicgames.com/documentation/en-us/unreal-engine/automation-test-framework-in-unreal-engine)
- [Automation Spec](https://dev.epicgames.com/documentation/en-us/unreal-engine/automation-spec-in-unreal-engine)
- [Running automation tests](https://dev.epicgames.com/documentation/unreal-engine/run-automation-tests-in-unreal-engine)
