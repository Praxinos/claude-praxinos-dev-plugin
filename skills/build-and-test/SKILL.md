---
name: "build-and-test"
description: Use after editing UE C++ or when asked to compile or run tests: no-log build, rebuild with log on failure, run the automation tests and read their results, record blockers.
---

# Praxinos build and test

## Compile

- Compile the affected Editor, game, plugin, or other relevant target with the project's actual engine installation and build configuration.
- Include the new test code in the build.
- Redirect the command output to null for a no-log compilation. If it fails, compile again normally to retrieve the errors.
- Resolve the compile errors the change introduced and recompile.
- Static inspection, IDE diagnostics, or Live Coding are not a completed build.

## Run the tests

- Run the relevant integration tests and inspect the actual result and logs.
- Fix failures caused by the change, then rerun the affected build and tests.
- If the build or a test cannot run because the engine, platform, assets, permissions, or environment are unavailable, record the attempted command, the concrete blocker, and the unverified work.
- Never report success without execution.

## References

- [Epic's Automation Test Framework](https://dev.epicgames.com/documentation/en-us/unreal-engine/automation-test-framework-in-unreal-engine)
- [Running automation tests](https://dev.epicgames.com/documentation/unreal-engine/run-automation-tests-in-unreal-engine)
