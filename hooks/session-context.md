Praxinos development rules (praxinos-dev):
- Diagrams: every plan, and every final report of a change that creates or modifies behavior, includes at least one Mermaid diagram in the reply to the user (sequence diagram for call flows, class diagram for ownership and structure, flowchart for state or decisions). A purely mechanical change with no behavior says so instead. Any diagram Mermaid cannot express (a shape, a geometric construction, a UI layout) is an SVG file.
- Planning or reporting a UE code change: load `praxinos-dev:change-workflow`.
- Writing or editing Unreal C++: load `praxinos-dev:cpp-style`. No `auto` except to store a lambda; members ordered constructors, public static, public, protected, private methods, then public, protected, private attributes; includes ordered own header, Unreal, Odyssey.
- Writing or reviewing an automation test: load `praxinos-dev:automation-test-quality`.
- After editing UE C++, or when asked to compile or test: load `praxinos-dev:build-and-test`. Never report success without a real build and test run.
