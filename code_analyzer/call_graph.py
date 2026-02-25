from __future__ import annotations

from collections import defaultdict

from .models import FileAnalysis


def _build_module_index(filepaths: list[str]) -> dict[str, list[str]]:
    """Map module-path suffixes to file paths.

    For ``src/requests/cookies.py`` this registers the suffixes
    ``cookies``, ``requests.cookies``, and ``src.requests.cookies``
    so that imports like ``from .cookies import X`` or
    ``from requests.cookies import X`` can be resolved.
    """
    index: dict[str, list[str]] = defaultdict(list)
    for filepath in filepaths:
        if not filepath.endswith(".py"):
            continue
        mod_path = filepath.replace("/", ".").replace("\\", ".")
        if mod_path.endswith(".py"):
            mod_path = mod_path[:-3]
        if mod_path.endswith(".__init__"):
            mod_path = mod_path[:-9]
        parts = mod_path.split(".")
        for i in range(len(parts)):
            suffix = ".".join(parts[i:])
            index[suffix].append(filepath)
    return index


def _build_import_map(
    analyses: dict[str, FileAnalysis],
    module_index: dict[str, list[str]],
) -> dict[str, dict[str, str]]:
    """For each file, map imported names to the file they were imported from.

    Returns ``{filepath: {imported_name: source_filepath}}``.
    Only names that resolve to exactly one repo file are included.
    """
    result: dict[str, dict[str, str]] = {}

    for filepath, analysis in analyses.items():
        imported_names: dict[str, str] = {}
        caller_dir = filepath.rsplit("/", 1)[0] if "/" in filepath else ""

        for imp in analysis.imports:
            clean = imp.lstrip(".")
            if "." not in clean:
                continue  # bare module import (e.g. "os"), not a name

            module_part, _, name = clean.rpartition(".")

            # Try the full module path first, then just the last segment.
            candidates: list[str] = []
            for mod_key in (module_part, module_part.rsplit(".", 1)[-1]):
                candidates = module_index.get(mod_key, [])
                if candidates:
                    break

            if not candidates:
                continue

            if len(candidates) == 1:
                imported_names[name] = candidates[0]
            else:
                # Prefer the file in the same directory as the caller.
                same_dir = [
                    c for c in candidates
                    if (c.rsplit("/", 1)[0] if "/" in c else "") == caller_dir
                ]
                if len(same_dir) == 1:
                    imported_names[name] = same_dir[0]

        if imported_names:
            result[filepath] = imported_names

    return result


def _narrow_candidates(
    candidates: list[str],
    caller_file: str,
    callee_name: str,
    file_imports: dict[str, str],
) -> list[str]:
    """Pick the most likely callees using import and locality info."""
    if len(candidates) <= 1:
        return candidates

    # 1. Same-file definitions win (self.method(), local helpers).
    same_file = [c for c in candidates if c.startswith(f"{caller_file}:")]
    if same_file:
        return same_file

    # 2. If the name was explicitly imported from a known file, use that.
    source = file_imports.get(callee_name)
    if source:
        from_import = [c for c in candidates if c.startswith(f"{source}:")]
        if from_import:
            return from_import

    # 3. Fall back to all candidates (no disambiguation possible).
    return candidates


def build_call_graph(analyses: dict[str, FileAnalysis]) -> dict[str, list[str]]:
    # Map function name -> list of qualified keys to handle name collisions
    defined_functions: dict[str, list[str]] = defaultdict(list)

    for filepath, analysis in analyses.items():
        for function in analysis.functions:
            defined_functions[function.name].append(f"{filepath}:{function.name}")
        for class_info in analysis.classes:
            for method in class_info.methods:
                defined_functions[method.name].append(f"{filepath}:{method.name}")

    # Build import resolution: {file: {name: source_file}}
    module_index = _build_module_index(list(analyses.keys()))
    import_map = _build_import_map(analyses, module_index)

    graph: dict[str, list[str]] = defaultdict(list)

    for filepath, analysis in analyses.items():
        all_functions = list(analysis.functions)
        for class_info in analysis.classes:
            all_functions.extend(class_info.methods)

        file_imports = import_map.get(filepath, {})

        for function in all_functions:
            caller_key = f"{filepath}:{function.name}"
            for callee_name in function.calls:
                candidates = defined_functions.get(callee_name, [])
                if not candidates:
                    continue

                resolved = _narrow_candidates(
                    candidates, filepath, callee_name, file_imports,
                )

                for callee_key in resolved:
                    if callee_key != caller_key and callee_key not in graph[caller_key]:
                        graph[caller_key].append(callee_key)

    return dict(graph)
