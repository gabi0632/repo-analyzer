import io
import re
import zipfile

import httpx

from config import get_settings

_GITHUB_URL_RE = re.compile(r"https?://github\.com/([^/]+)/([^/]+?)(?:\.git)?/?$")

_DOWNLOAD_TIMEOUT = httpx.Timeout(connect=10.0, read=120.0, write=10.0, pool=10.0)


def parse_github_url(url: str) -> tuple[str, str]:
    match = _GITHUB_URL_RE.match(url)
    if not match:
        raise ValueError(f"Invalid GitHub repository URL: {url}")
    return match.group(1), match.group(2)


async def download_repo_zip(owner: str, repo: str) -> bytes:
    url = f"https://api.github.com/repos/{owner}/{repo}/zipball/"
    headers: dict[str, str] = {}
    token = get_settings().GITHUB_TOKEN
    if token:
        headers["Authorization"] = f"Bearer {token}"
    async with httpx.AsyncClient(follow_redirects=True, timeout=_DOWNLOAD_TIMEOUT) as client:
        response = await client.get(url, headers=headers)
        response.raise_for_status()
        return response.content


def extract_zip_files(zip_bytes: bytes) -> dict[str, str]:
    files: dict[str, str] = {}
    with zipfile.ZipFile(io.BytesIO(zip_bytes)) as archive:
        for entry in archive.infolist():
            if entry.is_dir():
                continue
            # Strip top-level directory prefix (e.g. "owner-repo-sha/")
            _, _, relative_path = entry.filename.partition("/")
            if not relative_path:
                continue
            try:
                content = archive.read(entry).decode("utf-8")
            except (UnicodeDecodeError, ValueError):
                continue
            files[relative_path] = content
    return files
