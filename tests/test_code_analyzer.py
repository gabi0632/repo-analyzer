from code_analyzer.python_parser import parse_python_file
from code_analyzer.js_parser import parse_js_file
from code_analyzer.directory_tree import build_directory_tree
from code_analyzer.call_graph import build_call_graph


class TestPythonParser:
    def test_extracts_imports(self):
        code = "import os\nfrom pathlib import Path\n"
        result = parse_python_file("test.py", code)
        assert "os" in result.imports
        assert "pathlib.Path" in result.imports

    def test_extracts_functions(self):
        code = "def hello():\n    pass\n\nasync def world():\n    pass\n"
        result = parse_python_file("test.py", code)
        names = [f.name for f in result.functions]
        assert "hello" in names
        assert "world" in names

    def test_extracts_classes(self):
        code = "class Foo(Bar):\n    def method(self):\n        pass\n"
        result = parse_python_file("test.py", code)
        assert len(result.classes) == 1
        assert result.classes[0].name == "Foo"
        assert result.classes[0].bases == ["Bar"]
        assert result.classes[0].methods[0].name == "method"

    def test_handles_syntax_error(self):
        result = parse_python_file("bad.py", "def (broken syntax")
        assert result.path == "bad.py"
        assert result.functions == []

    def test_extracts_calls(self):
        code = "def main():\n    print('hi')\n    helper()\n"
        result = parse_python_file("test.py", code)
        assert "print" in result.functions[0].calls
        assert "helper" in result.functions[0].calls


class TestJsParser:
    def test_extracts_es6_imports(self):
        code = "import React from 'react';\nimport { useState } from 'react';\n"
        result = parse_js_file("app.tsx", code)
        assert "react" in result.imports

    def test_extracts_require_imports(self):
        code = "const express = require('express');\n"
        result = parse_js_file("app.js", code)
        assert "express" in result.imports

    def test_extracts_functions(self):
        code = "function hello() {}\nconst world = () => {}\n"
        result = parse_js_file("app.js", code)
        names = [f.name for f in result.functions]
        assert "hello" in names
        assert "world" in names

    def test_extracts_classes(self):
        code = "class App extends Component {\n  render() {\n    return null;\n  }\n}\n"
        result = parse_js_file("app.js", code)
        assert len(result.classes) == 1
        assert result.classes[0].name == "App"
        assert result.classes[0].bases == ["Component"]


class TestDirectoryTree:
    def test_builds_tree(self):
        files = {"src/main.py": "", "src/utils.py": "", "README.md": ""}
        tree = build_directory_tree(files)
        assert "src/" in tree
        assert "main.py" in tree
        assert "README.md" in tree

    def test_skips_filtered_paths(self):
        files = {"src/app.py": "", "node_modules/pkg/index.js": ""}
        tree = build_directory_tree(files)
        assert "node_modules" not in tree
        assert "app.py" in tree


class TestCallGraph:
    def test_resolves_cross_file_calls(self):
        from code_analyzer.models import FileAnalysis, FunctionInfo

        analyses = {
            "a.py": FileAnalysis(
                path="a.py",
                functions=[FunctionInfo(name="main", file_path="a.py", line_number=1, calls=["helper"])],
            ),
            "b.py": FileAnalysis(
                path="b.py",
                functions=[FunctionInfo(name="helper", file_path="b.py", line_number=1, calls=[])],
            ),
        }
        graph = build_call_graph(analyses)
        assert "a.py:main" in graph
        assert "b.py:helper" in graph["a.py:main"]

    def test_collision_without_imports_links_all(self):
        """Without import info, ambiguous names still link to all definitions."""
        from code_analyzer.models import FileAnalysis, FunctionInfo

        analyses = {
            "a.py": FileAnalysis(
                path="a.py",
                functions=[FunctionInfo(name="parse", file_path="a.py", line_number=1, calls=[])],
            ),
            "b.py": FileAnalysis(
                path="b.py",
                functions=[FunctionInfo(name="parse", file_path="b.py", line_number=1, calls=[])],
            ),
            "c.py": FileAnalysis(
                path="c.py",
                functions=[FunctionInfo(name="run", file_path="c.py", line_number=1, calls=["parse"])],
            ),
        }
        graph = build_call_graph(analyses)
        assert "a.py:parse" in graph["c.py:run"]
        assert "b.py:parse" in graph["c.py:run"]

    def test_collision_resolved_by_import(self):
        """When imports indicate the source, only the imported file is linked."""
        from code_analyzer.models import FileAnalysis, FunctionInfo

        analyses = {
            "a.py": FileAnalysis(
                path="a.py",
                functions=[FunctionInfo(name="parse", file_path="a.py", line_number=1, calls=[])],
            ),
            "b.py": FileAnalysis(
                path="b.py",
                functions=[FunctionInfo(name="parse", file_path="b.py", line_number=1, calls=[])],
            ),
            "c.py": FileAnalysis(
                path="c.py",
                imports=["a.parse"],  # from a import parse
                functions=[FunctionInfo(name="run", file_path="c.py", line_number=1, calls=["parse"])],
            ),
        }
        graph = build_call_graph(analyses)
        assert "a.py:parse" in graph["c.py:run"]
        assert "b.py:parse" not in graph["c.py:run"]

    def test_same_file_preferred_over_other_files(self):
        """Calls to names defined in the same file resolve locally."""
        from code_analyzer.models import FileAnalysis, FunctionInfo

        analyses = {
            "a.py": FileAnalysis(
                path="a.py",
                functions=[
                    FunctionInfo(name="helper", file_path="a.py", line_number=1, calls=[]),
                    FunctionInfo(name="main", file_path="a.py", line_number=5, calls=["helper"]),
                ],
            ),
            "b.py": FileAnalysis(
                path="b.py",
                functions=[FunctionInfo(name="helper", file_path="b.py", line_number=1, calls=[])],
            ),
        }
        graph = build_call_graph(analyses)
        assert graph["a.py:main"] == ["a.py:helper"]

    def test_package_import_resolution(self):
        """Imports like 'pkg.utils.func' resolve to the correct file."""
        from code_analyzer.models import FileAnalysis, FunctionInfo

        analyses = {
            "src/pkg/utils.py": FileAnalysis(
                path="src/pkg/utils.py",
                functions=[FunctionInfo(name="do_thing", file_path="src/pkg/utils.py", line_number=1, calls=[])],
            ),
            "src/pkg/main.py": FileAnalysis(
                path="src/pkg/main.py",
                imports=["pkg.utils.do_thing"],
                functions=[FunctionInfo(name="run", file_path="src/pkg/main.py", line_number=1, calls=["do_thing"])],
            ),
            "other/utils.py": FileAnalysis(
                path="other/utils.py",
                functions=[FunctionInfo(name="do_thing", file_path="other/utils.py", line_number=1, calls=[])],
            ),
        }
        graph = build_call_graph(analyses)
        assert graph["src/pkg/main.py:run"] == ["src/pkg/utils.py:do_thing"]
