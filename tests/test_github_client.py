import io
import zipfile

import pytest

from github_client import extract_zip_files, parse_github_url


class TestParseGithubUrl:
    def test_standard_url(self):
        assert parse_github_url("https://github.com/psf/requests") == ("psf", "requests")

    def test_url_with_git_suffix(self):
        assert parse_github_url("https://github.com/psf/requests.git") == ("psf", "requests")

    def test_url_with_trailing_slash(self):
        assert parse_github_url("https://github.com/psf/requests/") == ("psf", "requests")

    def test_http_url(self):
        assert parse_github_url("http://github.com/owner/repo") == ("owner", "repo")

    def test_invalid_url_raises(self):
        with pytest.raises(ValueError, match="Invalid GitHub repository URL"):
            parse_github_url("https://example.com/not-github")

    def test_empty_string_raises(self):
        with pytest.raises(ValueError):
            parse_github_url("")

    def test_subpath_url_raises(self):
        with pytest.raises(ValueError):
            parse_github_url("https://github.com/owner/repo/tree/main")


class TestExtractZipFiles:
    def _make_zip(self, file_map: dict[str, str]) -> bytes:
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as zf:
            for path, content in file_map.items():
                zf.writestr(path, content)
        return buf.getvalue()

    def test_strips_top_level_prefix(self):
        zb = self._make_zip({"owner-repo-abc123/src/main.py": "print('hi')"})
        files = extract_zip_files(zb)
        assert "src/main.py" in files
        assert files["src/main.py"] == "print('hi')"

    def test_skips_directories(self):
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as zf:
            # Add a directory entry manually (trailing slash marks it as dir)
            zf.writestr(zipfile.ZipInfo("owner-repo-abc123/src/"), "")
            zf.writestr("owner-repo-abc123/src/app.py", "x = 1")
        files = extract_zip_files(buf.getvalue())
        assert "src/app.py" in files
        assert len(files) == 1

    def test_skips_binary_files(self):
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as zf:
            zf.writestr("prefix/readme.md", "hello")
            # Write raw bytes that are invalid UTF-8 to simulate a real binary file
            zf.writestr("prefix/image.png", b"\x89PNG\r\n\x1a\n\xff\xfe")
        # The binary content will fail utf-8 decode and be skipped
        files = extract_zip_files(buf.getvalue())
        assert "readme.md" in files
        assert "image.png" not in files
