# Repo Summarizer

A FastAPI service that takes a GitHub repository URL, analyzes its codebase, and returns a structured summary powered by an LLM.

## Requirements

- Python 3.10+

## Setup

```bash
python3 -m venv .venv
source .venv/bin/activate        # macOS / Linux
# .venv\Scripts\activate         # Windows
pip install -r requirements.txt
cp .env.example .env
```

Edit `.env` and set:
- `NEBIUS_API_KEY` — your Nebius AI Studio API key (sign up at [Nebius Token Factory](https://tokenfactory.nebius.com/))
- `MODEL_NAME` — a model from the [Nebius AI Studio model list](https://studio.nebius.com/). Default: `Qwen/Qwen3-235B-A22B-Instruct-2507`
- `GITHUB_TOKEN` — *(optional)* a GitHub personal access token to raise the API rate limit from 60 to 5,000 requests/hour

## Run

```bash
python3 main.py
```

The server starts on `http://localhost:8000`.

## Usage

```bash
curl -X POST http://localhost:8000/summarize \
  -H "Content-Type: application/json" \
  -d '{"github_url": "https://github.com/psf/requests"}'
```

Example response:

```json
{
  "summary": "Requests is an elegant and simple HTTP library for Python, designed to make sending HTTP requests easy. It provides a high-level API for common operations like GET, POST, PUT, and DELETE while handling connection pooling, SSL verification, and cookie persistence automatically.",
  "technologies": ["Python", "urllib3", "chardet", "certifi", "idna"],
  "structure": "Core HTTP logic lives in src/requests/, with models.py defining Request/Response objects, adapters.py handling transport, and sessions.py managing connection state. Tests are in tests/."
}
```

The response is a JSON object with three fields:

- **summary** -- what the project does (2-4 sentences)
- **technologies** -- languages, frameworks, and tools used
- **structure** -- how the project is organized, referencing actual directory names

## Tests

```bash
pip install -r requirements-dev.txt
pytest
```

## Model Choice

The default model is **Qwen3-235B-A22B-Instruct-2507** via the Nebius AI Studio API. This is a large mixture-of-experts model (235B total, 22B active parameters) that provides strong code comprehension at low inference cost. You can swap it for any model available on [Nebius AI Studio](https://studio.nebius.com/) by changing `MODEL_NAME` in `.env`.

## How It Works

Rather than sending raw source code to the LLM (which would quickly exceed context limits for large repos), the service parses the codebase into a structured representation:

1. **Download** -- fetches the repository as a zip archive from the GitHub API.
2. **Analyze** -- parses source files into a structured tree of imports, classes, methods, functions, and their relationships. Python files are parsed with the `ast` module for full accuracy; JavaScript/TypeScript files use regex-based extraction; other languages get generic pattern matching.
3. **Build context** -- constructs a directory tree, a cross-file call graph, and extracts README and config file contents.
4. **Summarize** -- estimates the total prompt size in tokens (using a conservative 3.5 chars-per-token ratio) and chooses between a single LLM call for small repos or a parallel map-reduce strategy for large ones. Each chunk includes a directory overview for structural context, and concurrency is capped to avoid API rate limits. The LLM is constrained to a JSON schema for consistent, validated output.

This approach fits far more repository information into the context window than raw code would allow, and the map-reduce strategy ensures nothing is lost for large codebases.

## Repo Processing Strategy

**What is included:** README, directory tree, config/manifest files (package.json, pyproject.toml, Cargo.toml, etc.), and structured metadata extracted from source files (imports, function/class definitions, call relationships, docstrings).

**What is skipped:** Binary files (images, fonts), lock files (package-lock.json, poetry.lock, etc.), build artifacts (dist/, build/, .next/), dependency directories (node_modules/, .venv/), and cache files (__pycache__/, .pyc).

**Why:** Structured metadata captures the important signals (what technologies are used, how the code is organized, how modules relate to each other) while being far more compact than raw source code. This lets us analyze repos with thousands of files within the LLM's context window.

## Known Limitations

- The generic parser (Go, Rust, Java, C) uses regex and will miss some language-specific patterns such as Go interface methods, Rust `impl` blocks, or Java annotations. Python and JavaScript/TypeScript have dedicated, more accurate parsers.
- The LLM receives structured metadata rather than raw source code. For files that produce no metadata (e.g., shell scripts, plain-text configs), a truncated snippet of the raw content is included as a fallback so the LLM still has something to work with.
- Very large repositories are handled by map-reduce chunking, but monorepo structures with multiple independent projects inside are not detected -- they are treated as a single project.

## Modules

| File | Purpose |
|---|---|
| `config.py` | Application settings loaded from `.env` via pydantic-settings. Defines the API key, model name, API base URL, and max context size. |
| `github_client.py` | Parses GitHub URLs, downloads repository zip archives, and extracts file contents from the zip. |
| `code_analyzer/` | Static analysis package, split by language: |
| `code_analyzer/models.py` | Data models: `FunctionInfo`, `PropertyInfo`, `ClassInfo`, `FileAnalysis`. |
| `code_analyzer/filters.py` | File skip logic -- which directories, extensions, and filenames to ignore. |
| `code_analyzer/python_parser.py` | Python parser using the `ast` module for full-accuracy extraction of imports, functions, classes, and call sites. |
| `code_analyzer/js_parser.py` | JavaScript/TypeScript parser using regex for imports, functions, classes, and methods. |
| `code_analyzer/generic_parser.py` | Generic parser using regex for Go, Rust, Java, C, and other languages. |
| `code_analyzer/call_graph.py` | Builds a cross-file call graph mapping callers to callees. Uses import resolution to disambiguate name collisions (e.g., when multiple files define a function with the same name, the import path determines which one is linked). |
| `code_analyzer/directory_tree.py` | Builds an indented text tree from file paths. |
| `llm_client/` | LLM interaction package: |
| `llm_client/models.py` | `RepoSummary` Pydantic model returned by the API. |
| `llm_client/client.py` | LLM connection setup and the `call_llm()` function that sends prompts and parses responses. |
| `llm_client/chunking.py` | Logic for splitting large analyses into context-window-sized chunks. |
| `llm_client/summarizer.py` | Orchestrates summarization: single-pass for small repos, parallel map-reduce for large ones. |
| `llm_client/prompts/` | System and user prompt templates for single-pass, chunk, and reduce stages. |
| `main.py` | FastAPI application with a single `POST /summarize` endpoint that orchestrates the full pipeline. |
