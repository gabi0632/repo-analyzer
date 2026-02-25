from __future__ import annotations

import ast

from .models import ClassInfo, FileAnalysis, FunctionInfo, PropertyInfo


def _safe_unparse(node: ast.AST | None) -> str | None:
    """Attempt to unparse an AST node, returning None on failure."""
    if node is None:
        return None
    try:
        return ast.unparse(node)
    except Exception:
        return None


def _is_self_attr(node: ast.expr) -> bool:
    """Check whether *node* is a ``self.xxx`` attribute access."""
    return (
        isinstance(node, ast.Attribute)
        and isinstance(node.value, ast.Name)
        and node.value.id == "self"
    )


def _extract_calls(node: ast.AST) -> list[str]:
    calls: list[str] = []
    for descendant in ast.walk(node):
        if not isinstance(descendant, ast.Call):
            continue
        if isinstance(descendant.func, ast.Name):
            calls.append(descendant.func.id)
        elif isinstance(descendant.func, ast.Attribute):
            calls.append(descendant.func.attr)
    return calls


def _extract_init_properties(init_node: ast.FunctionDef) -> list[PropertyInfo]:
    properties: list[PropertyInfo] = []
    for statement in ast.walk(init_node):
        if isinstance(statement, ast.Assign):
            for assign_target in statement.targets:
                if _is_self_attr(assign_target):
                    properties.append(PropertyInfo(name=assign_target.attr))

        elif isinstance(statement, ast.AnnAssign) and _is_self_attr(statement.target):
            properties.append(PropertyInfo(
                name=statement.target.attr,
                type_annotation=_safe_unparse(statement.annotation),
                default_value=_safe_unparse(statement.value),
            ))
    return properties


def _to_function_info(
    node: ast.FunctionDef | ast.AsyncFunctionDef, path: str
) -> FunctionInfo:
    return FunctionInfo(
        name=node.name,
        file_path=path,
        line_number=node.lineno,
        calls=_extract_calls(node),
        docstring=ast.get_docstring(node),
    )


def parse_python_file(path: str, content: str) -> FileAnalysis:
    try:
        syntax_tree = ast.parse(content, filename=path)
    except SyntaxError:
        return FileAnalysis(path=path)

    imports: list[str] = []
    functions: list[FunctionInfo] = []
    classes: list[ClassInfo] = []

    for node in ast.iter_child_nodes(syntax_tree):
        if isinstance(node, ast.Import):
            for import_alias in node.names:
                imports.append(import_alias.name)

        elif isinstance(node, ast.ImportFrom):
            module_name = node.module or ""
            for import_alias in node.names:
                imports.append(f"{module_name}.{import_alias.name}")

        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            functions.append(_to_function_info(node, path))

        elif isinstance(node, ast.ClassDef):
            base_names = [
                base_name
                for base_name in (_safe_unparse(base) for base in node.bases)
                if base_name
            ]

            methods: list[FunctionInfo] = []
            properties: list[PropertyInfo] = []
            for body_item in node.body:
                if isinstance(body_item, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    methods.append(_to_function_info(body_item, path))
                    if body_item.name == "__init__":
                        properties = _extract_init_properties(body_item)

            classes.append(ClassInfo(
                name=node.name,
                file_path=path,
                bases=base_names,
                properties=properties,
                methods=methods,
                docstring=ast.get_docstring(node),
            ))

    return FileAnalysis(path=path, imports=imports, functions=functions, classes=classes)
