import json

from llm_client.chunking import (
    chars_to_tokens,
    estimate_total_prompt_size,
    json_serialized_length,
    split_into_chunks,
)


class TestJsonSerializedLength:
    def test_simple_dict(self):
        data = {"a": 1}
        assert json_serialized_length(data) == len(json.dumps(data))

    def test_nested_dict(self):
        data = {"a": {"b": [1, 2, 3]}}
        assert json_serialized_length(data) == len(json.dumps(data))


class TestCharsToTokens:
    def test_default_ratio(self):
        assert chars_to_tokens(350) == 100

    def test_rounds_down(self):
        assert chars_to_tokens(10) == 2  # 10 / 3.5 = 2.857 -> 2


class TestEstimateTotalPromptSize:
    def test_returns_positive_token_count(self):
        result = estimate_total_prompt_size(
            analysis={"file.py": {"imports": ["os"]}},
            call_graph={},
            readme="# Hello",
            tree="file.py",
            configs="",
            system_prompt="You are a bot.",
            user_template="Analyze: {readme_content}",
        )
        assert isinstance(result, int)
        assert result > 0

    def test_larger_input_gives_larger_estimate(self):
        small = estimate_total_prompt_size(
            analysis={"a.py": {}},
            call_graph={},
            readme="short",
            tree="a.py",
            configs="",
            system_prompt="sys",
            user_template="tmpl",
        )
        large = estimate_total_prompt_size(
            analysis={f"file{i}.py": {"imports": ["os", "sys"]} for i in range(50)},
            call_graph={"a:b": ["c:d"]},
            readme="A very long README " * 100,
            tree="file0.py\nfile1.py\n" * 50,
            configs="[project]\nname = test\n",
            system_prompt="sys",
            user_template="tmpl",
        )
        assert large > small


class TestSplitIntoChunks:
    def test_single_chunk_when_small(self):
        analysis = {"a.py": {"imports": ["os"]}}
        chunks = split_into_chunks(analysis, {}, max_tokens=10_000)
        assert len(chunks) == 1
        assert "a.py" in chunks[0][0]

    def test_multiple_chunks_when_large(self):
        analysis = {
            f"file{i}.py": {"imports": [f"mod{j}" for j in range(20)]}
            for i in range(20)
        }
        chunks = split_into_chunks(analysis, {}, max_tokens=500)
        assert len(chunks) > 1
        # All files appear across chunks
        all_files = set()
        for chunk_analysis, _ in chunks:
            all_files.update(chunk_analysis.keys())
        assert all_files == set(analysis.keys())

    def test_call_graph_edges_follow_files(self):
        analysis = {"a.py": {"imports": []}, "b.py": {"imports": []}}
        call_graph = {"a.py:main": ["b.py:helper"], "b.py:helper": []}
        chunks = split_into_chunks(analysis, call_graph, max_tokens=10_000)
        assert len(chunks) == 1
        _, chunk_graph = chunks[0]
        assert "a.py:main" in chunk_graph

    def test_oversized_single_file_gets_truncated(self):
        big_analysis = {
            "huge.py": {
                "imports": [f"mod{i}" for i in range(100)],
                "functions": [{"name": f"func{i}", "calls": []} for i in range(200)],
                "classes": [],
            }
        }
        chunks = split_into_chunks(big_analysis, {}, max_tokens=100)
        assert len(chunks) >= 1
        # File is present but truncated
        chunk_data = chunks[0][0]["huge.py"]
        assert len(chunk_data["functions"]) <= 20

    def test_empty_analysis(self):
        chunks = split_into_chunks({}, {}, max_tokens=10_000)
        assert chunks == []
