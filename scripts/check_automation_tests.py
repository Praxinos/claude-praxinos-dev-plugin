#!/usr/bin/env python3
"""Checks the mechanical part of the automation-test-quality rules of praxinos-dev.

The rules a script can decide are checked here and reported as violations: the folder and
the name of a test file, what a test of each kind must not use, and the access of the
automation tests to the non-public code (the nested class FTest and the wrappers). The rules that need judgment
(does this assertion catch a regression, is this oracle independent) are left to the
automation-test-reviewer agent.

Run it from the repository to check:
    check_automation_tests.py PATH...     the given files or folders
    check_automation_tests.py --changed   the files that differ from HEAD, untracked ones included
    check_automation_tests.py --staged    the staged files, as they are in the working tree

Claude Code hooks (the event is read on stdin):
    check_automation_tests.py --hook session-start   records the files that already differ from HEAD
    check_automation_tests.py --hook post-edit       reports the violations of the file just written
    check_automation_tests.py --hook stop            blocks on new violations, then asks for the review

Exit code: 0 without violation, 1 with violations or a usage error, 2 when the stop hook asks Claude to act.
The session-start and post-edit hooks always exit 0.
"""

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Set, Tuple

KINDS = ("Core", "Undo", "Assets", "Driven")
SOURCE_SUFFIXES = (".cpp", ".h")

ACCESS_FOLDER = "Access"
ACCESS_DECLARATION = re.compile(r"^\s*(?:class|struct)\s+FTest\s*;")
ACCESS_DEFINITION = re.compile(r"\b(?:class|struct)\s+(?:\w+_API\s+)?(?:\w+\s*::\s*)+FTest\b[^;{]*\{")
TESTS_INCLUDE = re.compile(r'^[ \t]*#[ \t]*include[ \t]+"[^"\n]*\bTests/[^"\n]*"', re.MULTILINE)
CONDITIONAL_DIRECTIVE = re.compile(r"^[ \t]*#[ \t]*(if|ifdef|ifndef|endif)\b", re.MULTILINE)
ACCESS_SPECIFIER = re.compile(r"\s*(public|protected|private)\s*:")
# The form FTest replaces: a public section of the production class, for the tests only
OLD_SECTION_MARKER = re.compile(r"//~\s*(Begin|End)\s+Access for the automation tests", re.IGNORECASE)
OLD_TESTS_ONLY_SENTENCE = "For the automation tests only"

TEST_DECLARATION = re.compile(
    r"\b(?:IMPLEMENT_(?:SIMPLE|COMPLEX|CUSTOM_SIMPLE|CUSTOM_COMPLEX)_AUTOMATION_TEST(?:_PRIVATE)?"
    r"|BEGIN_DEFINE_SPEC|DEFINE_SPEC)\s*\("
)
TRANSACTION_USE = re.compile(
    r"\bFScopedTransaction\b|\bUndoTransaction\s*\(|\bRedoTransaction\s*\(|\bBeginTransaction\s*\("
    r"|\bGEditor\s*->\s*Trans\b|\bGUndo\b"
)
ASSET_ON_DISK = re.compile(r"\bSavePackage\s*\(|\bUPackage::Save\s*\(|\bRegisterMountPoint\s*\(")
SANDBOX_TYPE = re.compile(r"\bF\w*Sandbox\w*\b")
TRANSACTION_BUFFER_TYPE = re.compile(r"\bF\w*TransactionBuffer\w*\b")
AUTOMATION_GUARD = re.compile(r"#\s*if\b[^\n]*\bWITH_DEV_AUTOMATION_TESTS\b[^\n]*")
TYPE_DECLARATION = re.compile(r"\b(?:class|struct)\s+(?:\w+_API\s+)?(\w+)[^;{()]*\{")


@dataclass(frozen=True)
class Finding:
    """One rule broken in one file."""

    path: str
    line: int
    rule: str
    message: str

    def format(self) -> str:
        """Returns the finding as one "path:line: violation [rule] message" line."""
        return f"{self.path}:{self.line}: violation [{self.rule}] {self.message}"


def blank(fragment: str) -> str:
    """Returns the fragment with every character but its line ends replaced by a space."""
    return "".join(char if char in "\r\n" else " " for char in fragment)


def strip_comments(text: str, *, keep_strings: bool = True) -> str:
    """Blanks the comments of C++ text, and its literals when asked; offsets and lines stay the same."""
    result: List[str] = []
    index = 0
    length = len(text)
    while index < length:
        char = text[index]
        following = text[index + 1] if index + 1 < length else ""
        if char == "/" and following == "/":
            end = index
            while True:
                line_end = text.find("\n", end)
                if line_end == -1:
                    end = length
                    break
                end = line_end
                if not text[index:line_end].rstrip("\r").endswith("\\"):
                    break
                end = line_end + 1
            result.append(blank(text[index:end]))
            index = end
        elif char == "/" and following == "*":
            end = text.find("*/", index + 2)
            end = length if end == -1 else end + 2
            result.append(blank(text[index:end]))
            index = end
        elif char == "R" and following == '"' and (index == 0 or not (text[index - 1].isalnum() or text[index - 1] == "_")):
            open_paren = text.find("(", index + 2)
            close = -1
            if open_paren != -1 and open_paren - index - 2 <= 16:
                close = text.find(")" + text[index + 2:open_paren] + '"', open_paren)
            if close == -1:
                result.append(char)
                index += 1
                continue
            end = close + (open_paren - index - 2) + 2
            literal = text[index:end]
            result.append(literal if keep_strings else 'R"' + blank(literal[2:-1]) + '"')
            index = end
        elif char == '"' or char == "'":
            end = index + 1
            while end < length and text[end] != char and text[end] != "\n":
                end += 2 if text[end] == "\\" else 1
            end = min(end + 1, length)
            literal = text[index:end]
            if keep_strings or len(literal) < 2:
                result.append(literal)
            else:
                result.append(char + blank(literal[1:-1]) + literal[-1])
            index = end
        else:
            result.append(char)
            index += 1
    return "".join(result)


def line_of(text: str, offset: int) -> int:
    """Returns the 1-based line number of offset in text."""
    return text.count("\n", 0, offset) + 1


def matching_close(code: str, open_offset: int) -> int:
    """Returns the offset of the bracket that closes the one at open_offset, or -1."""
    depth = 0
    for index in range(open_offset, len(code)):
        char = code[index]
        if char in "([{":
            depth += 1
        elif char in ")]}":
            depth -= 1
            if depth == 0:
                return index
    return -1


def call_arguments(code: str, open_paren: int) -> Optional[List[str]]:
    """Returns the top-level arguments of the call that opens at open_paren, in code without literals."""
    close = matching_close(code, open_paren)
    if close == -1:
        return None
    arguments: List[str] = []
    depth = 0
    start = open_paren + 1
    for index in range(open_paren + 1, close):
        char = code[index]
        if char in "([{":
            depth += 1
        elif char in ")]}":
            depth -= 1
        elif char == "," and depth == 0:
            arguments.append(code[start:index])
            start = index + 1
    arguments.append(code[start:close])
    return arguments


def test_location(path: Path) -> Optional[Tuple[str, Path, List[str]]]:
    """Returns the module of a file under Private/Tests, its Tests folder and its folders below, or None."""
    resolved = path.resolve()
    parts = resolved.parts
    for index in range(len(parts) - 2, 1, -1):
        if parts[index] == "Tests" and parts[index - 1] == "Private":
            return parts[index - 2], Path(*parts[:index + 1]), list(parts[index + 1:-1])
    return None


def read_text(path: Path) -> Optional[str]:
    """Returns the text of the file, or None when it cannot be read."""
    try:
        return path.read_text(encoding="utf-8-sig", errors="replace")
    except OSError:
        return None


_HELPER_CACHE: Dict[Path, Tuple[Set[str], Set[str]]] = {}


def module_helpers(tests_folder: Path) -> Tuple[Set[str], Set[str]]:
    """Returns the types of the module's test headers that write assets on disk, and those that use transactions."""
    if tests_folder in _HELPER_CACHE:
        return _HELPER_CACHE[tests_folder]
    asset_types: Set[str] = set()
    transaction_types: Set[str] = set()
    for header in sorted(tests_folder.rglob("*.h")):
        text = read_text(header)
        if text is None:
            continue
        bare = strip_comments(text, keep_strings=False)
        for match in TYPE_DECLARATION.finditer(bare):
            close = matching_close(bare, match.end() - 1)
            if close == -1:
                continue
            body = bare[match.end():close]
            if ASSET_ON_DISK.search(body):
                asset_types.add(match.group(1))
            if TRANSACTION_USE.search(body):
                transaction_types.add(match.group(1))
    _HELPER_CACHE[tests_folder] = (asset_types, transaction_types)
    return _HELPER_CACHE[tests_folder]


def first_use(bare: str, pattern: "re.Pattern[str]", types: Set[str], type_pattern: "re.Pattern[str]") -> Optional[int]:
    """Returns the offset of the first direct use, or of the first use of a helper type, or None."""
    offsets: List[int] = []
    match = pattern.search(bare)
    if match:
        offsets.append(match.start())
    match = type_pattern.search(bare)
    if match:
        offsets.append(match.start())
    for name in types:
        match = re.search(rf"\b{re.escape(name)}\b", bare)
        if match:
            offsets.append(match.start())
    return min(offsets) if offsets else None


def check_test_file(path: Path, display: str, text: str) -> List[Finding]:
    """Returns the findings of a .cpp file that declares automation tests."""
    findings: List[Finding] = []
    bare = strip_comments(text, keep_strings=False)

    def add(offset: int, rule: str, message: str) -> None:
        findings.append(Finding(display, line_of(text, offset), rule, message))

    first_test = TEST_DECLARATION.search(bare)
    first_offset = first_test.start() if first_test else 0
    location = test_location(path)
    kind: Optional[str] = None
    asset_types: Set[str] = set()
    transaction_types: Set[str] = set()

    if location is None:
        add(first_offset, "layout",
            "automation tests live under the module's Private/Tests/<Kind> folder (Core, Undo, Assets or Driven)")
    else:
        module, tests_folder, folders = location
        asset_types, transaction_types = module_helpers(tests_folder)
        if folders and folders[0] in KINDS:
            kind = folders[0]
        if kind is None or len(folders) != 1:
            where = "/".join(["Tests"] + folders)
            add(first_offset, "layout",
                f"test file is in {where}: it goes directly in Tests/Core, Tests/Undo, Tests/Assets or Tests/Driven, "
                "by the kind of its tests")
        kinds = re.escape(kind) if kind else "(?:" + "|".join(KINDS) + ")"
        if not re.match(rf"^{re.escape(module)}{kinds}_[A-Za-z0-9]+_Tests\.cpp$", path.name):
            add(first_offset, "file-name",
                f"file name must be {module}{kind if kind else '{Kind}'}_{{Category}}_Tests.cpp")

    transaction = first_use(bare, TRANSACTION_USE, transaction_types, TRANSACTION_BUFFER_TYPE)
    asset = first_use(bare, ASSET_ON_DISK, asset_types, SANDBOX_TYPE)
    guard = AUTOMATION_GUARD.search(bare)
    is_runtime = guard is not None and re.search(r"!\s*WITH_EDITOR\b", guard.group(0)) is not None

    if kind == "Core" and transaction is not None:
        add(transaction, "core-no-transaction",
            "a Core test opens no transaction: move the test to Tests/Undo, or test the behavior without undo")
    if kind in ("Core", "Undo", "Driven") and asset is not None:
        add(asset, "assets-kind",
            f"a {kind} test creates no asset on disk: move the test to Tests/Assets")
    if kind == "Assets":
        has_sandbox = SANDBOX_TYPE.search(bare) is not None
        direct_save = ASSET_ON_DISK.search(bare)
        if direct_save and not has_sandbox:
            add(direct_save.start(), "assets-sandbox",
                "an Assets test creates its assets through the sandbox helper of the module "
                "(Saved/Automation/Tmp/{Module}Tests)")

    if is_runtime and guard is not None:
        editor_only_tests = 0
        for match in TEST_DECLARATION.finditer(bare):
            arguments = ",".join(call_arguments(bare, match.end() - 1) or [])
            if "EditorContext" in arguments and "ClientContext" not in arguments:
                editor_only_tests += 1
                add(match.start(), "runtime-test",
                    "a runtime test (file guarded by !WITH_EDITOR) is flagged EAutomationTestFlags::ClientContext")
        if editor_only_tests == 0 and "ClientContext" not in bare:
            add(guard.start(), "runtime-test",
                "a runtime test (file guarded by !WITH_EDITOR) is flagged EAutomationTestFlags::ClientContext")

    return findings


def access_of_line(bare_lines: List[str], number: int) -> Optional[str]:
    """Returns the access (public, protected, private) of the member declared on the 1-based line, or None outside a class."""
    depth = 0
    for index in range(number - 2, -1, -1):
        line = bare_lines[index]
        depth += line.count("}") - line.count("{")
        if depth > 0:
            continue
        if depth < 0:
            for back in range(index, max(index - 6, -1), -1):
                owner = re.search(r"\b(class|struct|union|namespace)\b", bare_lines[back])
                if owner:
                    return {"class": "private", "struct": "public", "union": "public"}.get(owner.group(1))
            return None
        specifier = ACCESS_SPECIFIER.match(line)
        if specifier:
            return specifier.group(1)
    return None


def check_access_definitions(path: Path, display: str, text: str) -> List[Finding]:
    """Checks where the nested classes FTest are defined: a header of Private/Tests/Access, in the automation guard."""
    findings: List[Finding] = []
    bare = strip_comments(text, keep_strings=False)
    location = test_location(path)

    for definition in ACCESS_DEFINITION.finditer(bare):
        number = line_of(text, definition.start())

        def add(message: str) -> None:
            findings.append(Finding(display, number, "test-access", message))

        if location is None or location[2] != [ACCESS_FOLDER] or path.suffix != ".h":
            add("a nested class FTest is defined in a header of the module's Private/Tests/Access folder")
        elif not re.match(rf"^{re.escape(location[0])}TestAccess_\w+\.h$", path.name):
            add(f"file name must be {location[0]}TestAccess_{{Owner}}.h")
        if AUTOMATION_GUARD.search(bare, 0, definition.start()) is None:
            add("a nested class FTest is defined under #if WITH_DEV_AUTOMATION_TESTS")

    return findings


def check_production_file(path: Path, display: str, text: str) -> List[Finding]:
    """Checks, in a production file, the access given to the automation tests."""
    findings: List[Finding] = []
    lines = text.splitlines()
    bare_lines = strip_comments(text, keep_strings=False).splitlines()
    bare_lines.extend([""] * (len(lines) - len(bare_lines)))

    def add(number: int, message: str) -> None:
        findings.append(Finding(display, number, "test-access", message))

    def has_comment_above(number: int) -> bool:
        """Tells whether a comment line is directly above the 1-based line."""
        return number >= 2 and bool(lines[number - 2].strip()) and not bare_lines[number - 2].strip()

    if path.suffix == ".h":
        for number, line in enumerate(lines, start=1):
            is_comment = bool(line.strip()) and not bare_lines[number - 1].strip()
            marker = OLD_SECTION_MARKER.match(line.strip())
            if marker:
                if marker.group(1).lower() == "begin":
                    add(number,
                        "no section of the production class is for the automation tests only: "
                        'declare "class FTest;" and put the access in Private/Tests/Access')
            elif is_comment and OLD_TESTS_ONLY_SENTENCE.lower() in line.lower():
                add(number,
                    "no function of the production code is for the automation tests only: "
                    "the tests reach the non-public code through the nested class FTest")

            if ACCESS_DECLARATION.match(bare_lines[number - 1]):
                access = access_of_line(bare_lines, number)
                if access is None:
                    add(number, '"class FTest;" is declared inside the production class it gives access to')
                elif access != "public":
                    add(number, '"class FTest;" is declared in a public part of the class')
                if not has_comment_above(number):
                    add(number, '"class FTest;" has a doc comment which says it is the access of the automation tests')
                following = next((bare_lines[i].strip() for i in range(number, len(lines)) if bare_lines[i].strip()), "")
                if access is not None and not following.startswith("}"):
                    add(number, '"class FTest;" is the last declaration of the class, after the private attributes')

    if path.suffix == ".cpp":
        code = strip_comments(text)
        for include in TESTS_INCLUDE.finditer(code):
            number = line_of(text, include.start())
            guard = None
            for candidate in AUTOMATION_GUARD.finditer(code, 0, include.start()):
                guard = candidate
            block_end = -1
            if guard is not None:
                depth = 1
                for directive in CONDITIONAL_DIRECTIVE.finditer(code, guard.end()):
                    depth += -1 if directive.group(1) == "endif" else 1
                    if depth == 0:
                        block_end = directive.start()
                        break
            if guard is None or (block_end != -1 and block_end < include.start()):
                add(number, "a production file includes a header of the Tests folder only under #if WITH_DEV_AUTOMATION_TESTS")
            elif block_end != -1:
                line_end = code.find("\n", block_end)
                if line_end != -1 and code[line_end:].strip():
                    add(number,
                        "the wrappers for the automation tests go at the bottom of the file: "
                        "nothing follows their #if WITH_DEV_AUTOMATION_TESTS block")

    return findings


def display_path(path: Path, root: Optional[Path]) -> str:
    """Returns the path relative to root in POSIX form, or the path unchanged when root does not contain it."""
    if root is not None:
        try:
            return path.resolve().relative_to(root.resolve()).as_posix()
        except ValueError:
            pass
    return str(path)


def declares_tests(path: Path, text: Optional[str] = None) -> bool:
    """Tells whether the file is a .cpp that declares automation tests; reads the file when text is None."""
    if path.suffix != ".cpp":
        return False
    text = read_text(path) if text is None else text
    return text is not None and TEST_DECLARATION.search(strip_comments(text, keep_strings=False)) is not None


def check_file(path: Path, root: Optional[Path] = None) -> List[Finding]:
    """Checks one source file; returns nothing for a file the rules do not concern."""
    if path.suffix not in SOURCE_SUFFIXES:
        return []
    text = read_text(path)
    if text is None:
        return []
    display = display_path(path, root)
    findings = check_access_definitions(path, display, text)
    if declares_tests(path, text):
        findings += check_test_file(path, display, text)
    elif test_location(path) is None:
        findings += check_production_file(path, display, text)
    return findings


def expand(paths: Iterable[Path]) -> List[Path]:
    """Returns the given files plus the .cpp and .h files under the given folders; skips paths that do not exist."""
    files: List[Path] = []
    for path in paths:
        if path.is_dir():
            for suffix in SOURCE_SUFFIXES:
                files.extend(sorted(path.rglob(f"*{suffix}")))
        elif path.is_file():
            files.append(path)
    return files


def git(arguments: List[str], cwd: Path) -> Optional[str]:
    """Runs git in cwd and returns its standard output, or None when git fails or cannot start."""
    try:
        result = subprocess.run(["git"] + arguments, cwd=str(cwd), capture_output=True, text=True,
                                encoding="utf-8", errors="replace", timeout=30)
    except (OSError, subprocess.SubprocessError):
        return None
    return result.stdout if result.returncode == 0 else None


def git_root(cwd: Path) -> Optional[Path]:
    """Returns the top folder of the git repository that contains cwd, or None."""
    if not cwd.is_dir():
        return None
    output = git(["rev-parse", "--show-toplevel"], cwd)
    return Path(output.strip()) if output and output.strip() else None


def changed_files(root: Path, *, staged: bool) -> List[Path]:
    """Returns the source files that differ from HEAD, or only the staged ones."""
    names: List[str] = []
    if staged:
        output = git(["diff", "--cached", "--name-only", "--diff-filter=ACMR", "-z"], root)
        names = [name for name in (output or "").split("\0") if name]
    else:
        output = git(["status", "--porcelain", "-z", "--untracked-files=all"], root)
        entries = (output or "").split("\0")
        index = 0
        while index < len(entries):
            entry = entries[index]
            index += 1
            if len(entry) < 4:
                continue
            status, name = entry[:2], entry[3:]
            if status[0] in "RC":
                index += 1  # the next entry is the path the file was renamed or copied from
            if "D" in status:
                continue
            names.append(name)
    files = [root / name for name in names]
    return [path for path in files if path.suffix in SOURCE_SUFFIXES and path.is_file()]


def report(findings: Iterable[Finding]) -> List[str]:
    """Returns one formatted line per finding, sorted by path, line and rule."""
    ordered = sorted(findings, key=lambda item: (item.path, item.line, item.rule))
    return [finding.format() for finding in ordered]


# --- Claude Code hooks -------------------------------------------------------------------------

CHECKER = f'python "{Path(__file__).resolve().as_posix()}"'


def state_path(session_id: str) -> Path:
    """Returns the path of the session's state file, creating its folder."""
    base = os.environ.get("CLAUDE_PLUGIN_DATA") or os.path.join(tempfile.gettempdir(), "praxinos-dev")
    folder = Path(base) / "automation-test-check"
    folder.mkdir(parents=True, exist_ok=True)
    safe_id = re.sub(r"[^A-Za-z0-9_.-]", "_", session_id or "no-session")
    return folder / f"{safe_id}.json"


def load_state(session_id: str) -> Dict:
    """Returns the saved state of the session, or an empty dict when none can be read."""
    try:
        state = json.loads(state_path(session_id).read_text(encoding="utf-8"))
        return state if isinstance(state, dict) else {}
    except (OSError, ValueError):
        return {}


def save_state(session_id: str, state: Dict) -> None:
    """Saves the state of the session."""
    try:
        state_path(session_id).write_text(json.dumps(state), encoding="utf-8")
    except OSError:
        pass


def digest(text: str) -> str:
    """Returns the SHA-256 hex digest of text."""
    return hashlib.sha256(text.encode("utf-8", errors="replace")).hexdigest()


def read_event() -> Dict:
    """Returns the hook event read on stdin, or an empty dict when it is not a JSON object."""
    try:
        event = json.loads(sys.stdin.read() or "{}")
        return event if isinstance(event, dict) else {}
    except ValueError:
        return {}


def changed_digests(root: Path) -> Dict[str, str]:
    """Returns the digest of each source file that differs from HEAD, by its path from the root."""
    digests: Dict[str, str] = {}
    for path in changed_files(root, staged=False):
        digests[display_path(path, root)] = digest(read_text(path) or "")
    return digests


def hook_session_start() -> int:
    """At the start of a session: records the files that already differ from HEAD, and prints the checker path."""
    event = read_event()
    print(f"- Checker script of the automation test rules: {CHECKER}")
    root = git_root(Path(event.get("cwd") or os.getcwd()))
    if root is None:
        return 0
    session_id = str(event.get("session_id") or "")
    state = load_state(session_id)
    if "seen" not in state:
        # A session that resumes or compacts keeps the record of its first start.
        state["seen"] = changed_digests(root)
        save_state(session_id, state)
    return 0


def hook_post_edit() -> int:
    """After a Write or an Edit: tells Claude, once per file state, the violations of the file it just wrote."""
    event = read_event()
    tool_input = event.get("tool_input")
    file_path = tool_input.get("file_path") if isinstance(tool_input, dict) else None
    if not file_path:
        return 0
    path = Path(str(file_path))
    cwd = Path(event.get("cwd") or os.getcwd())
    if not path.is_absolute():
        path = cwd / path
    if path.suffix not in SOURCE_SUFFIXES or not path.is_file():
        return 0
    root = git_root(path.parent)
    violations = check_file(path, root)
    session_id = str(event.get("session_id") or "")
    state = load_state(session_id)
    told = state.setdefault("told", {})
    key = str(path.resolve())
    signature = digest("\n".join(sorted(f"{finding.rule}|{finding.message}" for finding in violations)))
    if not violations or told.get(key) == signature:
        return 0
    told[key] = signature
    save_state(session_id, state)
    lines = ["praxinos-dev automation-test-quality: the file just written breaks rules a script can check. "
             "Fix them now, or tell the user which you leave and why."]
    lines.extend(report(violations))
    lines.append(f"Checker: {CHECKER} <files>")
    message = "\n".join(lines)[:9000]
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "PostToolUse", "additionalContext": message}}))
    return 0


def hook_stop() -> int:
    """Each time Claude finishes a reply: blocks on new violations, then asks for the review of the changed tests."""
    event = read_event()
    root = git_root(Path(event.get("cwd") or os.getcwd()))
    if root is None:
        return 0
    session_id = str(event.get("session_id") or "")
    state = load_state(session_id)
    current = changed_digests(root)
    if "seen" not in state:
        # The session started before the plugin recorded its start: take the record now.
        state["seen"] = current
        save_state(session_id, state)
        return 0

    seen: Dict[str, str] = state["seen"]
    touched = sorted(name for name, value in current.items() if seen.get(name) != value)
    if not touched:
        return 0

    violations: List[Finding] = []
    for name in touched:
        violations.extend(check_file(root / name, root))
    violations_digest = digest("\n".join(report(violations)))
    previous_block = state.get("last_block") if event.get("stop_hook_active") else None

    if violations and state.get("violations") != violations_digest:
        state["violations"] = violations_digest
        state["last_block"] = "violations"
        save_state(session_id, state)
        print("praxinos-dev automation-test-quality: files changed since the session started break rules a script can check. "
              "Fix them, or tell the user which you leave and why, then finish.", file=sys.stderr)
        print("\n".join(report(violations)), file=sys.stderr)
        print(f"Checker: {CHECKER} --changed", file=sys.stderr)
        return 2

    # A file whose content was already in the tree under another path was only moved: the checker is enough for it.
    known_contents = set(seen.values())
    asked: Dict[str, str] = state.setdefault("review_asked", {})
    to_review = [name for name in touched
                 if current[name] not in known_contents and asked.get(name) != current[name]
                 and declares_tests(root / name)]

    if to_review and previous_block != "review":
        for name in to_review:
            asked[name] = current[name]
        state["last_block"] = "review"
        save_state(session_id, state)
        print("praxinos-dev automation-test-quality: automation tests were added or changed since the last reply:",
              file=sys.stderr)
        for name in to_review:
            print(f"  {name}", file=sys.stderr)
        print("If these tests were added or changed in substance and no reviewer has read them since, dispatch the "
              "praxinos-dev:automation-test-reviewer agent once: give it the tests (file and test name), the path of "
              f"the checker ({CHECKER}), and not your conclusions. Then apply each finding or tell the user why you "
              "leave it. If they were already reviewed, or only moved, renamed or reformatted, finish without a review.",
              file=sys.stderr)
        return 2

    # Nothing new to say: what changed since the last reply is recorded as seen.
    state["seen"] = current
    state["violations"] = violations_digest
    state["last_block"] = None
    for name in touched:
        asked[name] = current[name]
    save_state(session_id, state)
    return 0


def main() -> int:
    """Runs the check or the hook the command line asks for; returns the exit code."""
    parser = argparse.ArgumentParser(description="Check the mechanical automation-test-quality rules.")
    parser.add_argument("paths", nargs="*", type=Path, help="files or folders to check")
    parser.add_argument("--changed", action="store_true", help="check the files that differ from HEAD")
    parser.add_argument("--staged", action="store_true", help="check the staged files, as they are in the working tree")
    parser.add_argument("--hook", choices=("session-start", "post-edit", "stop"), help="run as a Claude Code hook")
    arguments = parser.parse_args()

    if arguments.hook == "session-start":
        return hook_session_start()
    if arguments.hook == "post-edit":
        return hook_post_edit()
    if arguments.hook == "stop":
        return hook_stop()

    root = git_root(Path.cwd())
    files: List[Path] = expand(arguments.paths)
    if arguments.changed or arguments.staged:
        if root is None:
            print("not in a git repository", file=sys.stderr)
            return 1
        files.extend(changed_files(root, staged=arguments.staged))
    elif not arguments.paths:
        parser.print_usage(sys.stderr)
        return 1

    files = list(dict.fromkeys(files))
    findings: List[Finding] = []
    for path in files:
        findings.extend(check_file(path, root))
    for line in report(findings):
        print(line)
    print(f"{len(findings)} violation(s) in {len(files)} file(s) checked.")
    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main())
