from __future__ import annotations

import os

SKIP_DIRS = {
    "node_modules", ".git", "__pycache__", ".venv", "venv",
    "dist", "build", ".next", ".nuxt", "vendor",
}

SKIP_EXTENSIONS = {
    ".pyc", ".whl", ".egg", ".min.js", ".min.css", ".map",
    ".png", ".jpg", ".jpeg", ".gif", ".ico", ".svg",
    ".woff", ".woff2", ".ttf", ".eot",
}

SKIP_FILENAMES = {
    "package-lock.json", "yarn.lock", "poetry.lock", "Pipfile.lock",
    "pnpm-lock.yaml", "composer.lock", "Gemfile.lock", "Cargo.lock",
    ".DS_Store",
}


def is_skippable_path(path: str) -> bool:
    parts = path.replace("\\", "/").split("/")
    if SKIP_DIRS.intersection(parts):
        return True

    basename = os.path.basename(path)
    if basename in SKIP_FILENAMES:
        return True

    return any(basename.endswith(extension) for extension in SKIP_EXTENSIONS)
