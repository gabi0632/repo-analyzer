from __future__ import annotations

import json

from config import CHARS_PER_TOKEN


def json_serialized_length(data: object) -> int:
    """Return the character length of an object when serialized to JSON."""
    return len(json.dumps(data, default=str))


def chars_to_tokens(char_count: int) -> int:
    """Convert a character count to an estimated token count."""
    return int(char_count / CHARS_PER_TOKEN)


def estimate_total_prompt_size(
    analysis: dict,
    call_graph: dict,
    readme: str,
    tree: str,
    configs: str,
    system_prompt: str,
    user_template: str,
) -> int:
    """Estimate the total token count of a single-pass prompt."""
    template_overhead = len(user_template) + len(system_prompt)
    context_size = len(readme) + len(tree) + len(configs)
    data_size = json_serialized_length(analysis) + json_serialized_length(call_graph)
    return chars_to_tokens(template_overhead + context_size + data_size)


def _truncate_entry(file_data: dict, max_items: int = 20) -> dict:
    """Truncate functions/classes lists in a file analysis to fit the budget."""
    truncated = dict(file_data)
    for key in ("functions", "classes"):
        if key in truncated and isinstance(truncated[key], list) and len(truncated[key]) > max_items:
            truncated[key] = truncated[key][:max_items]
    return truncated


def split_into_chunks(
    analysis: dict, call_graph: dict, max_tokens: int
) -> list[tuple[dict, dict]]:
    """Split file analysis and call graph into chunks that fit the context window."""
    chunks: list[tuple[dict, dict]] = []
    current_analysis: dict = {}
    current_graph: dict = {}
    current_tokens = 0

    # Reserve tokens for prompt template overhead
    budget = max_tokens - chars_to_tokens(2000)

    for filepath, file_data in analysis.items():
        file_graph = {
            caller: callees
            for caller, callees in call_graph.items()
            if caller.startswith(f"{filepath}:")
        }
        graph_chars = json_serialized_length(file_graph) if file_graph else 0

        entry_chars = json_serialized_length({filepath: file_data})
        entry_tokens = chars_to_tokens(entry_chars + graph_chars)

        # Truncate oversized entries so they fit in a single chunk
        if entry_tokens > budget:
            file_data = _truncate_entry(file_data)
            entry_chars = json_serialized_length({filepath: file_data})
            entry_tokens = chars_to_tokens(entry_chars + graph_chars)

        if current_tokens + entry_tokens > budget and current_analysis:
            chunks.append((current_analysis, current_graph))
            current_analysis = {}
            current_graph = {}
            current_tokens = 0

        current_analysis[filepath] = file_data
        current_graph.update(file_graph)
        current_tokens += entry_tokens

    if current_analysis:
        chunks.append((current_analysis, current_graph))

    return chunks
