from __future__ import annotations

import os

from .call_graph import build_call_graph
from .directory_tree import build_directory_tree
from .filters import is_skippable_path
from .generic_parser import parse_generic_file
from .js_parser import parse_js_file
from .models import ClassInfo, FileAnalysis, FunctionInfo, PropertyInfo
from .python_parser import parse_python_file

_JS_EXTENSIONS = {".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs"}

_MAX_SNIPPET_CHARS = 500


def _is_low_metadata(analysis: FileAnalysis) -> bool:
    return not analysis.imports and not analysis.functions and not analysis.classes


def analyze_repo(files: dict[str, str]) -> dict[str, FileAnalysis]:
    results: dict[str, FileAnalysis] = {}
    for filepath, content in files.items():
        if is_skippable_path(filepath):
            continue

        file_extension = os.path.splitext(filepath)[1].lower()
        if file_extension == ".py":
            analysis = parse_python_file(filepath, content)
        elif file_extension in _JS_EXTENSIONS:
            analysis = parse_js_file(filepath, content)
        else:
            analysis = parse_generic_file(filepath, content)

        if _is_low_metadata(analysis) and content.strip():
            analysis.snippet = content[:_MAX_SNIPPET_CHARS]

        results[filepath] = analysis

    return results


__all__ = [
    "analyze_repo",
    "build_call_graph",
    "build_directory_tree",
    "FileAnalysis",
    "FunctionInfo",
    "ClassInfo",
    "PropertyInfo",
]
