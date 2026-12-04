---
name: "cpp-style"
description: Use when writing or editing Unreal C++ (.h, .cpp) in a Praxinos project: no auto, repeated evaluations stored once, member and include order, Doxygen syntax and location.
---

# Praxinos C++ style

These rules add to the code-style plugins (`code-style-core`, `code-style-cpp`, `code-style-cpp-unreal`), which already cover the Epic coding standard, doc comments on every declaration and hoisted range-for containers.

## General

- Follow the [Epic C++ Coding Standard](https://dev.epicgames.com/documentation/en-us/unreal-engine/epic-cplusplus-coding-standard-for-unreal-engine) version matching the project when available.
- Use the project's UE version and existing conventions, without unrelated formatting changes.
- Preserve the line-ending format (LF or CRLF) required by the repository's Git configuration.

## No `auto`

Do not use `auto` in code you create or modify, except to store a lambda.

## Repeated evaluations

When a function would evaluate the same accessor, lookup, or cast more than once to reach the same data (in successive statements, or in a loop condition or body):

- Store the result once in a local variable and reuse it.
- Keep separate calls when the result can differ between evaluations: different arguments, data that depends on the loop iteration, or data modified in between.

The type of a container hoisted out of a range-for comes from `code-style-cpp`'s *Hoisted iteration locals*.

## Member order

Organize members in classes and structs in this order:

1. Destructor and constructor
2. Public static methods
3. Public non-static methods
4. Protected methods
5. Private methods
6. Public attributes
7. Protected attributes
8. Private attributes

## Include order

Organize `#include` directives in this order:

1. The .cpp file's associated header
2. Unreal headers
3. Odyssey headers

In headers, the `.generated.h` include stays last.

## Documentation

- Write doc comments in Doxygen syntax.
- Document general behavior and architecture in the `Documentation/Doxygen` folder.
