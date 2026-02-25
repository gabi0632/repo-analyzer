import asyncio
import logging
from contextlib import asynccontextmanager

import httpx
import openai
import uvicorn
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from code_analyzer import analyze_repo, build_call_graph, build_directory_tree
from config import REQUEST_TIMEOUT_SECONDS, get_settings
from github_client import download_repo_zip, extract_zip_files, parse_github_url
from llm_client import RepoSummary, generate_summary

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    if not settings.NEBIUS_API_KEY:
        raise RuntimeError("NEBIUS_API_KEY is not set. Add it to .env or export it as an environment variable.")
    logger.info("Settings validated — NEBIUS_API_KEY is set, model=%s", settings.MODEL_NAME)
    yield


app = FastAPI(title="Repo Summarizer", lifespan=lifespan)


@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException) -> JSONResponse:
    return JSONResponse(
        status_code=exc.status_code,
        content={"status": "error", "message": exc.detail},
    )


_README_NAMES = {"readme.md", "readme.rst", "readme.txt", "readme"}

_CONFIG_NAMES = {
    "package.json",
    "pyproject.toml",
    "Cargo.toml",
    "go.mod",
    "pom.xml",
    "build.gradle",
    "build.gradle.kts",
    "composer.json",
    "Gemfile",
    "requirements.txt",
    "setup.py",
    "setup.cfg",
    "tsconfig.json",
    "Makefile",
    "CMakeLists.txt",
}


class SummarizeRequest(BaseModel):
    github_url: str


def _find_readme(files: dict[str, str]) -> str:
    """Return the content of the root-level README (preferred) or the first nested one found."""
    best: str = ""
    for path, content in files.items():
        if path.lower().split("/")[-1] in _README_NAMES:
            if "/" not in path:
                return content
            if not best:
                best = content
    return best


def _collect_configs(files: dict[str, str]) -> str:
    """Concatenate all recognised config files into a single string."""
    parts = [
        f"--- {path} ---\n{content}"
        for path, content in files.items()
        if path.split("/")[-1] in _CONFIG_NAMES
    ]
    return "\n\n".join(parts)


@app.post("/summarize", response_model=RepoSummary)
async def summarize(request: SummarizeRequest) -> RepoSummary:
    logger.info("Received summarize request for %s", request.github_url)

    try:
        owner, repo = parse_github_url(request.github_url)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    try:
        return await asyncio.wait_for(
            _process_repo(owner, repo),
            timeout=REQUEST_TIMEOUT_SECONDS,
        )
    except asyncio.TimeoutError:
        logger.error("Request timed out for %s/%s after %ds", owner, repo, REQUEST_TIMEOUT_SECONDS)
        raise HTTPException(status_code=504, detail="Request timed out while processing the repository")


async def _process_repo(owner: str, repo: str) -> RepoSummary:
    try:
        zip_bytes = await download_repo_zip(owner, repo)
    except httpx.HTTPStatusError as exc:
        if exc.response.status_code == 404:
            raise HTTPException(status_code=404, detail=f"Repository not found: {owner}/{repo}")
        raise HTTPException(status_code=502, detail=f"GitHub API error: {exc.response.status_code}")
    except httpx.RequestError as exc:
        raise HTTPException(status_code=502, detail=f"Failed to download repository: {exc}")

    files = extract_zip_files(zip_bytes)
    logger.info("Extracted %d files from %s/%s", len(files), owner, repo)

    analyses = await asyncio.to_thread(analyze_repo, files)
    logger.info("Analyzed %d source files", len(analyses))

    analysis_dict = {filepath: file_analysis.model_dump() for filepath, file_analysis in analyses.items()}

    try:
        summary = await generate_summary(
            analysis=analysis_dict,
            call_graph=build_call_graph(analyses),
            tree=build_directory_tree(files),
            readme=_find_readme(files),
            configs=_collect_configs(files),
        )
    except (openai.APIError, openai.APIConnectionError) as exc:
        logger.error("LLM API error for %s/%s: %s", owner, repo, exc)
        raise HTTPException(status_code=502, detail=f"LLM API error: {exc}")
    except ValueError as exc:
        logger.error("LLM returned invalid response for %s/%s: %s", owner, repo, exc)
        raise HTTPException(status_code=502, detail=f"LLM returned invalid response: {exc}")

    if not summary.summary or not summary.technologies:
        logger.warning("LLM returned empty summary or technologies for %s/%s", owner, repo)
        raise HTTPException(
            status_code=502,
            detail="LLM returned an incomplete summary (empty summary or technologies list)",
        )

    logger.info("Successfully summarized %s/%s (%d technologies)", owner, repo, len(summary.technologies))
    return summary


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    uvicorn.run("main:app", host="0.0.0.0", port=8000)
