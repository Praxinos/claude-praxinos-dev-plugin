---
name: "build-and-test"
description: Use after editing UE C++ or when asked to compile or run tests: no-log build, rebuild with log on failure, game target build for runtime code, run the automation tests in the editor and the runtime tests in a cooked client, read their results, record blockers.
---

# Praxinos build and test

## Compile

- Compile the affected Editor, game, plugin, or other relevant target with the project's actual engine installation and build configuration.
- Include the new test code in the build.
- Redirect the command output to null for a no-log compilation. If it fails, compile again normally to retrieve the errors.
- Resolve the compile errors the change introduced and recompile.
- Static inspection, IDE diagnostics, or Live Coding are not a completed build.

## Compile the runtime target

The Editor target does not compile code under `#if !WITH_EDITOR`, and it compiles runtime modules with `WITH_EDITOR` set. An Editor build alone therefore proves nothing about the packaged game.

- Also compile the game target, in Development, when the change touches:
  - a module that is not editor-only (type `Runtime` in the `.uplugin` or `.uproject`);
  - code under `#if !WITH_EDITOR` or `#if WITH_EDITOR`, in any module;
  - a runtime test (see *Run the runtime tests*);
  - a `*.Build.cs` or `*.Target.cs` file.
- With an installed engine, the game target shares the binaries of `UnrealGame`: its `DefaultBuildSettings` must be the version the engine was built with (`BuildSettingsVersion.V8` for UE 5.9). An older version changes `IncludeTestsFolder` and UnrealBuildTool refuses the target. Raise the version in the game `*.Target.cs`. Do not set `BuildEnvironment = TargetBuildEnvironment.Unique` or `bOverrideBuildEnvironment`.
- From `BuildSettingsVersion.V8`, a `Tests` folder at the root of a module is left out of the build. Tests in `Private/Tests` are still compiled.
- In the build log, check that the runtime test files were compiled. A file the target leaves out compiles nothing and reports no error.

## Run the tests

- Run the relevant integration tests and inspect the actual result and logs.
- Fix failures caused by the change, then rerun the affected build and tests.
- If the build or a test cannot run because the engine, platform, assets, permissions, or environment are unavailable, record the attempted command, the concrete blocker, and the unverified work.
- Never report success without execution.

## Run the runtime tests

A runtime test is guarded by `#if WITH_DEV_AUTOMATION_TESTS && !WITH_EDITOR` and flagged `EAutomationTestFlags::ClientContext`. The Editor never compiles it nor runs it: it runs only in a cooked client. When the change touches runtime code or a runtime test:

1. Write the fixtures. A runtime test that loads a cooked asset names, in its skip message, the Editor test that writes it. Run that test in the Editor with the arguments it asks for.
2. Cook and stage the client, without rebuilding: `RunUAT BuildCookRun -project=<uproject> -platform=Win64 -clientconfig=Development -skipbuild -nocompileeditor -cook -stage -pak -CookDir=<folder of the fixtures> -stagingdirectory=<temporary folder>`.
   - `-CookDir` is needed: an asset no map references is not cooked.
   - Stage into a temporary folder, so that the user's own staged build is not replaced.
3. Run the staged client: `<staging>/Windows/<Project>/Binaries/Win64/<Project>.exe <Project> -ExecCmds="Automation RunTests <filter>;Quit" -unattended -nosplash -nosound -RenderOffScreen -abslog=<log>`, with the same fixture arguments as in step 1.
4. Read the log:
   - `Found N automation tests`: N is the number of runtime tests the filter declares. Fewer means some were not compiled.
   - One `Test Completed. Result={...}` line per test.
   - A `SKIPPED:` warning is not a pass: supply what it says is missing and run again.
5. Delete the fixtures the run generated, and do not commit them.

Then check the whole suite: every declared automation test ran either in the Editor or in the client. A test that ran in neither is unverified work.

When the cook fails on an asset the change does not touch, report the asset and the error. `-IgnoreCookErrors` may be used to reach the tests; say so in the report.

## References

- [Epic's Automation Test Framework](https://dev.epicgames.com/documentation/en-us/unreal-engine/automation-test-framework-in-unreal-engine)
- [Running automation tests](https://dev.epicgames.com/documentation/unreal-engine/run-automation-tests-in-unreal-engine)
