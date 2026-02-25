from unittest.mock import AsyncMock, patch

import pytest
from fastapi.testclient import TestClient

from llm_client.models import RepoSummary


@pytest.fixture
def client():
    from main import app
    return TestClient(app)


MOCK_SUMMARY = RepoSummary(
    summary="A test project.",
    technologies=["Python"],
    structure="Single file project.",
)


class TestSummarizeEndpoint:
    def test_invalid_url_returns_400(self, client):
        resp = client.post("/summarize", json={"github_url": "not-a-url"})
        assert resp.status_code == 400
        data = resp.json()
        assert data["status"] == "error"
        assert "message" in data

    def test_missing_field_returns_422(self, client):
        resp = client.post("/summarize", json={})
        assert resp.status_code == 422

    @patch("main.download_repo_zip", new_callable=AsyncMock)
    @patch("main.generate_summary", new_callable=AsyncMock, return_value=MOCK_SUMMARY)
    @patch("main.extract_zip_files", return_value={"README.md": "# Test"})
    @patch("main.analyze_repo", return_value={})
    @patch("main.build_call_graph", return_value={})
    @patch("main.build_directory_tree", return_value="README.md")
    def test_valid_request_returns_summary(
        self, mock_tree, mock_graph, mock_analyze, mock_extract, mock_llm, mock_dl, client
    ):
        mock_dl.return_value = b"fake-zip"
        resp = client.post(
            "/summarize",
            json={"github_url": "https://github.com/test/repo"},
        )
        assert resp.status_code == 200
        data = resp.json()
        assert "summary" in data
        assert "technologies" in data
        assert "structure" in data
