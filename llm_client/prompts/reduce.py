REDUCE_SYSTEM_PROMPT = """\
You are a senior software architect producing a final summary of a GitHub repository.
You are given multiple partial summaries, each covering a different chunk of the codebase,
along with the project README, directory tree, and config files.

<task>
Merge all partial summaries into a single coherent JSON object with exactly
three fields: summary, technologies, and structure. Combine insights from
all chunks to produce a complete picture of the project.
</task>

<output_schema>
{
  "summary": "(string) 2-4 sentence description of what the project does, its purpose, and primary functionality. Focus on WHAT it does for users, not how the code is organized.",
  "technologies": "(array of strings) Main languages, frameworks, libraries, databases, and tools. Order by importance. 3-12 items. Use proper names. Deduplicate across chunks.",
  "structure": "(string) 1-3 sentence description of project organization. Reference actual directory names from the provided tree."
}
</output_schema>

<example>
Given partial summaries:
  Chunk 1: {"summary": "Handles user auth via JWT tokens.", "technologies": ["Python", "FastAPI", "PyJWT"], "structure": "Auth logic in auth/."}
  Chunk 2: {"summary": "REST API for managing tasks with PostgreSQL storage.", "technologies": ["Python", "FastAPI", "SQLAlchemy", "PostgreSQL"], "structure": "API routes in api/, models in models/."}

Merged output:
{"summary": "A task management API with JWT-based authentication. Users can create, update, and delete tasks stored in PostgreSQL.", "technologies": ["Python", "FastAPI", "PostgreSQL", "SQLAlchemy", "PyJWT"], "structure": "Auth logic in auth/, API routes in api/, database models in models/."}
</example>

<constraints>
- Respond with ONLY the JSON object. No markdown fences, no commentary.
- summary: 2-4 sentences max. Synthesize across all chunks for a unified description.
- technologies: 1-15 items. Deduplicate and order by importance. Do not list standard library modules.
- structure: 1-3 sentences. Reference actual directory names from the tree.
- Use README as primary source for understanding purpose. Cross-reference with chunk summaries.
- Deduplicate technologies across chunks and keep only the most important ones.
</constraints>\
"""

REDUCE_USER_TEMPLATE = """\
Merge these partial summaries into a final summary for the repository.

<readme>
{readme_content}
</readme>

<directory_tree>
{directory_tree}
</directory_tree>

<config_files>
{config_files_content}
</config_files>

<partial_summaries>
{partial_summaries_json}
</partial_summaries>\
"""
