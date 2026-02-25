"""
Debug script: runs the full analysis pipeline for a repo and dumps
the exact data that would be sent to the LLM, without calling the LLM.
"""

import asyncio
import json
import sys

from code_analyzer import analyze_repo, build_call_graph, build_directory_tree
from github_client import download_repo_zip, extract_zip_files, parse_github_url

# ── README / config helpers (same as main.py) ──────────────────────
_README_NAMES = {"readme.md", "readme.rst", "readme.txt", "readme"}
_CONFIG_NAMES = {
    "package.json", "pyproject.toml", "Cargo.toml", "go.mod", "pom.xml",
    "build.gradle", "build.gradle.kts", "composer.json", "Gemfile",
    "requirements.txt", "setup.py", "setup.cfg", "tsconfig.json",
    "Makefile", "CMakeLists.txt",
}


def _find_readme(files):
    best = ""
    for path, content in files.items():
        if path.lower().split("/")[-1] in _README_NAMES:
            if "/" not in path:
                return content
            if not best:
                best = content
    return best


def _collect_configs(files):
    parts = [
        f"--- {path} ---\n{content}"
        for path, content in files.items()
        if path.split("/")[-1] in _CONFIG_NAMES
    ]
    return "\n\n".join(parts)


async def main():
    url = sys.argv[1] if len(sys.argv) > 1 else "https://github.com/psf/requests"
    owner, repo = parse_github_url(url)
    print(f"Downloading {owner}/{repo} ...")

    zip_bytes = await download_repo_zip(owner, repo)
    files = extract_zip_files(zip_bytes)
    print(f"Extracted {len(files)} files\n")

    analyses = analyze_repo(files)
    print(f"Analyzed {len(analyses)} source files\n")

    analysis_dict = {fp: fa.model_dump() for fp, fa in analyses.items()}
    call_graph = build_call_graph(analyses)
    tree = build_directory_tree(files)
    readme = _find_readme(files)
    configs = _collect_configs(files)

    output = {
        "directory_tree": tree,
        "readme_preview": readme[:2000] + ("..." if len(readme) > 2000 else ""),
        "configs_preview": configs[:2000] + ("..." if len(configs) > 2000 else ""),
        "file_analysis": analysis_dict,
        "call_graph": call_graph,
        "stats": {
            "total_files_extracted": len(files),
            "files_analyzed": len(analyses),
            "files_with_classes": sum(1 for a in analyses.values() if a.classes),
            "files_with_functions": sum(1 for a in analyses.values() if a.functions),
            "total_functions": sum(len(a.functions) for a in analyses.values()),
            "total_classes": sum(len(a.classes) for a in analyses.values()),
            "call_graph_edges": sum(len(v) for v in call_graph.values()),
        },
    }

    out_file = f"{owner}_{repo}_analysis.json"
    with open(out_file, "w") as f:
        json.dump(output, f, indent=2, default=str)

    print(f"=== Stats ===")
    for k, v in output["stats"].items():
        print(f"  {k}: {v}")

    print(f"\n=== Directory Tree ===")
    print(tree[:3000])

    print(f"\n=== Call Graph (first 30 edges) ===")
    for i, (caller, callees) in enumerate(call_graph.items()):
        if i >= 30:
            print(f"  ... ({len(call_graph) - 30} more)")
            break
        print(f"  {caller} -> {callees}")

    print(f"\nFull output saved to: {out_file}")


if __name__ == "__main__":
    asyncio.run(main())
