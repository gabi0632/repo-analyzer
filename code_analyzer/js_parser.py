from __future__ import annotations

import re

from .models import ClassInfo, FileAnalysis, FunctionInfo

_ES6_IMPORT_RE = re.compile(r"""import\s+.*?from\s+['"](.+?)['"]""")
_REQUIRE_RE = re.compile(r"""require\(\s*['"](.+?)['"]\s*\)""")

_FUNCTION_PATTERNS = [
    re.compile(r"""^(?:export\s+)?(?:async\s+)?function\s+(\w+)\s*\("""),
    re.compile(r"""^(?:export\s+)?(?:const|let|var)\s+(\w+)\s*=\s*(?:async\s+)?function"""),
    re.compile(r"""^(?:export\s+)?(?:const|let|var)\s+(\w+)\s*=\s*(?:async\s+)?\("""),
    re.compile(r"""^(?:export\s+)?(?:const|let|var)\s+(\w+)\s*=\s*(?:async\s+)?\w+\s*=>\s*"""),
]

_CLASS_RE = re.compile(
    r"""^(?:export\s+)?(?:default\s+)?(?:abstract\s+)?class\s+(\w+)"""
    r"""(?:\s+extends\s+(\w+))?(?:\s+implements\s+(\w+))?"""
)

_METHOD_RE = re.compile(
    r"""^\s+(?:async\s+)?(?:static\s+)?(?:get\s+|set\s+)?(\w+)\s*\("""
)

_CONTROL_FLOW_KEYWORDS = {"if", "for", "while", "switch", "catch", "return"}


def _extract_imports(content: str) -> list[str]:
    imports = [import_match.group(1) for import_match in _ES6_IMPORT_RE.finditer(content)]
    imports += [require_match.group(1) for require_match in _REQUIRE_RE.finditer(content)]
    return imports


def _extract_class_methods(lines: list[str], start_index: int, path: str) -> tuple[list[FunctionInfo], int]:
    """Walk lines inside a class body (tracking braces) and return (methods, end_line_index)."""
    start_line = lines[start_index].strip()
    brace_count = start_line.count("{") - start_line.count("}")
    methods: list[FunctionInfo] = []
    current_index = start_index + 1

    while current_index < len(lines) and brace_count > 0:
        current_line = lines[current_index]
        brace_count += current_line.count("{") - current_line.count("}")

        method_match = _METHOD_RE.match(current_line)
        if method_match and method_match.group(1) not in _CONTROL_FLOW_KEYWORDS:
            methods.append(FunctionInfo(
                name=method_match.group(1),
                file_path=path,
                line_number=current_index + 1,
            ))

        current_index += 1

    return methods, current_index


def _try_parse_class(lines: list[str], line_index: int, path: str) -> tuple[ClassInfo | None, int]:
    """Try to parse a class starting at line_index. Returns (None, 0) if the line isn't a class."""
    class_match = _CLASS_RE.match(lines[line_index].strip())
    if not class_match:
        return None, 0

    base_classes = [group for group in class_match.groups()[1:] if group]
    methods, end_index = _extract_class_methods(lines, line_index, path)

    class_info = ClassInfo(name=class_match.group(1), file_path=path, bases=base_classes, methods=methods)
    return class_info, end_index


def _try_parse_function(line: str, line_index: int, path: str) -> FunctionInfo | None:
    """Try to match a top-level function declaration. Returns None if no match."""
    for pattern in _FUNCTION_PATTERNS:
        func_match = pattern.match(line)
        if func_match:
            return FunctionInfo(name=func_match.group(1), file_path=path, line_number=line_index + 1)
    return None


def parse_js_file(path: str, content: str) -> FileAnalysis:
    imports = _extract_imports(content)
    source_lines = content.split("\n")
    functions: list[FunctionInfo] = []
    classes: list[ClassInfo] = []

    line_index = 0
    while line_index < len(source_lines):
        stripped_line = source_lines[line_index].strip()

        parsed_class, end_index = _try_parse_class(source_lines, line_index, path)
        if parsed_class:
            classes.append(parsed_class)
            line_index = end_index
            continue

        parsed_function = _try_parse_function(stripped_line, line_index, path)
        if parsed_function:
            functions.append(parsed_function)

        line_index += 1

    return FileAnalysis(path=path, imports=imports, functions=functions, classes=classes)
