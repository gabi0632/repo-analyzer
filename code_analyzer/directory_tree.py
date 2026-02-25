from __future__ import annotations

from .filters import is_skippable_path


def build_directory_tree(files: dict[str, str]) -> str:
    tree: dict = {}

    for filepath in sorted(files):
        if is_skippable_path(filepath):
            continue
        path_segments = filepath.replace("\\", "/").split("/")
        current_node = tree
        for segment in path_segments:
            current_node = current_node.setdefault(segment, {})

    output_lines: list[str] = []

    def _render(node: dict, indent_level: int) -> None:
        directories = sorted(
            name for name, children in node.items() if children
        )
        leaf_files = sorted(
            name for name, children in node.items() if not children
        )
        for directory in directories:
            output_lines.append("  " * indent_level + directory + "/")
            _render(node[directory], indent_level + 1)
        for file_name in leaf_files:
            output_lines.append("  " * indent_level + file_name)

    _render(tree, 0)
    return "\n".join(output_lines)
