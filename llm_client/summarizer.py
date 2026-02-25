from __future__ import annotations

import asyncio
import json
import logging

from config import get_settings

from .chunking import chars_to_tokens, estimate_total_prompt_size, split_into_chunks
from .client import call_llm
from .models import RepoSummary
from .prompts import (
    CHUNK_SYSTEM_PROMPT,
    CHUNK_USER_TEMPLATE,
    REDUCE_SYSTEM_PROMPT,
    REDUCE_USER_TEMPLATE,
    SINGLE_PASS_SYSTEM_PROMPT,
    SINGLE_PASS_USER_TEMPLATE,
)

logger = logging.getLogger(__name__)

_LLM_CONCURRENCY = 5


async def _summarize_single_pass(
    analysis: dict, call_graph: dict, tree: str, readme: str, configs: str,
) -> RepoSummary:
    """Summarize when the entire repo fits in one LLM request."""
    user_prompt = SINGLE_PASS_USER_TEMPLATE.format(
        readme_content=readme,
        directory_tree=tree,
        file_analysis_json=json.dumps(analysis, default=str),
        call_graph_json=json.dumps(call_graph, default=str),
        config_files_content=configs,
    )
    return await call_llm(SINGLE_PASS_SYSTEM_PROMPT, user_prompt)


async def _summarize_chunk(
    chunk_analysis: dict,
    chunk_graph: dict,
    chunk_index: int,
    total_chunks: int,
    directory_overview: str,
) -> RepoSummary:
    """Summarize a single chunk of the repo (map step)."""
    user_prompt = CHUNK_USER_TEMPLATE.format(
        chunk_index=chunk_index,
        total_chunks=total_chunks,
        directory_overview=directory_overview,
        file_analysis_json=json.dumps(chunk_analysis, default=str),
        call_graph_json=json.dumps(chunk_graph, default=str),
    )
    return await call_llm(CHUNK_SYSTEM_PROMPT, user_prompt)


async def _merge_partial_summaries(
    partial_summaries: list[RepoSummary], tree: str, readme: str, configs: str,
) -> RepoSummary:
    """Merge all partial chunk summaries into a final summary (reduce step)."""
    max_context = get_settings().MAX_CONTEXT_TOKENS
    summaries_data = [summary.model_dump() for summary in partial_summaries]

    # Estimate reduce prompt size; if too large, trim earlier summaries to fit.
    reduce_payload = json.dumps(summaries_data)
    prompt_chars = len(REDUCE_SYSTEM_PROMPT) + len(REDUCE_USER_TEMPLATE) + len(readme) + len(tree) + len(configs) + len(reduce_payload)
    if chars_to_tokens(prompt_chars) > max_context:
        logger.warning("Reduce prompt (~%d tokens) exceeds limit, trimming partial summaries", chars_to_tokens(prompt_chars))
        for s in summaries_data[: len(summaries_data) // 2]:
            s.pop("structure", None)
            s.pop("technologies", None)
        reduce_payload = json.dumps(summaries_data)

    reduce_prompt = REDUCE_USER_TEMPLATE.format(
        readme_content=readme,
        directory_tree=tree,
        config_files_content=configs,
        partial_summaries_json=reduce_payload,
    )
    return await call_llm(REDUCE_SYSTEM_PROMPT, reduce_prompt)


async def _summarize_map_reduce(
    analysis: dict, call_graph: dict, tree: str, readme: str, configs: str,
) -> RepoSummary:
    """Split the repo into chunks, summarize each in parallel, then merge all summaries."""
    max_context = get_settings().MAX_CONTEXT_TOKENS
    chunks = split_into_chunks(analysis, call_graph, max_context)
    logger.info("Map-reduce: splitting into %d chunks", len(chunks))
    semaphore = asyncio.Semaphore(_LLM_CONCURRENCY)

    directory_overview = "\n".join(
        line for line in tree.splitlines() if line.rstrip().endswith("/")
    )

    async def _limited_summarize(
        chunk_analysis: dict, chunk_graph: dict, idx: int,
    ) -> RepoSummary:
        async with semaphore:
            return await _summarize_chunk(
                chunk_analysis, chunk_graph, idx, len(chunks), directory_overview,
            )

    tasks = [
        _limited_summarize(chunk_analysis, chunk_graph, idx)
        for idx, (chunk_analysis, chunk_graph) in enumerate(chunks, 1)
    ]
    partial_summaries = await asyncio.gather(*tasks)

    return await _merge_partial_summaries(list(partial_summaries), tree, readme, configs)


async def generate_summary(
    analysis: dict,
    call_graph: dict,
    tree: str,
    readme: str,
    configs: str,
) -> RepoSummary:
    """Generate a summary for a repository. Uses single-pass or map-reduce depending on size."""
    total_size = estimate_total_prompt_size(
        analysis, call_graph, readme, tree, configs,
        system_prompt=SINGLE_PASS_SYSTEM_PROMPT,
        user_template=SINGLE_PASS_USER_TEMPLATE,
    )

    max_context = get_settings().MAX_CONTEXT_TOKENS
    if total_size <= max_context:
        logger.info("Using single-pass strategy (~%d tokens)", total_size)
        return await _summarize_single_pass(analysis, call_graph, tree, readme, configs)

    logger.info("Using map-reduce strategy (~%d tokens exceeds %d limit)", total_size, max_context)
    return await _summarize_map_reduce(analysis, call_graph, tree, readme, configs)
