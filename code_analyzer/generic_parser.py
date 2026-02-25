from __future__ import annotations

import re

from .models import ClassInfo, FileAnalysis, FunctionInfo

_IMPORT_PATTERNS = [
    re.compile(r"""^\s*import\s+(.+)"""),
    re.compile(r"""^\s*use\s+(.+);"""),
    re.compile(r"""^\s*#include\s+[<"](.+)[>"]"""),
    re.compile(r"""^\s*using\s+(.+);"""),
    re.compile(r"""^\s*require\s+(.+)"""),
]

_FUNCTION_PATTERNS = [
    re.compile(r"""^\s*(?:pub\s+)?(?:async\s+)?fn\s+(\w+)"""),
    re.compile(r"""^\s*func\s+(\w+)"""),
    re.compile(r"""^\s*def\s+(\w+)"""),
    re.compile(
        r"""^\s*(?:public|private|protected|static|\s)+\s+"""
        r"""(?:void|int|String|boolean|long|double|float|char|[\w<>\[\]]+)\s+(\w+)\s*\("""
    ),
]

_CLASS_PATTERNS = [
    re.compile(r"""^\s*(?:pub\s+)?(?:abstract\s+)?class\s+(\w+)"""),
    re.compile(r"""^\s*(?:pub\s+)?struct\s+(\w+)"""),
    re.compile(r"""^\s*type\s+(\w+)\s+struct"""),
    re.compile(r"""^\s*(?:pub\s+)?(?:trait|interface)\s+(\w+)"""),
    re.compile(r"""^\s*(?:pub\s+)?enum\s+(\w+)"""),
]


def _first_match(patterns: list[re.Pattern], text: str) -> re.Match | None:
    """Return the first pattern match against *text*, or None."""
    for pattern in patterns:
        result = pattern.match(text)
        if result:
            return result
    return None


def parse_generic_file(path: str, content: str) -> FileAnalysis:
    imports: list[str] = []
    functions: list[FunctionInfo] = []
    classes: list[ClassInfo] = []

    for line_index, line in enumerate(content.split("\n")):
        import_match = _first_match(_IMPORT_PATTERNS, line)
        if import_match:
            imports.append(import_match.group(1).strip())

        func_match = _first_match(_FUNCTION_PATTERNS, line)
        if func_match:
            functions.append(FunctionInfo(
                name=func_match.group(1),
                file_path=path,
                line_number=line_index + 1,
            ))

        class_match = _first_match(_CLASS_PATTERNS, line)
        if class_match:
            classes.append(ClassInfo(name=class_match.group(1), file_path=path))

    return FileAnalysis(path=path, imports=imports, functions=functions, classes=classes)
