from code_analyzer.filters import is_skippable_path


class TestIsSkippablePath:
    def test_node_modules(self):
        assert is_skippable_path("node_modules/lodash/index.js") is True

    def test_pycache(self):
        assert is_skippable_path("src/__pycache__/module.cpython-310.pyc") is True

    def test_venv(self):
        assert is_skippable_path(".venv/lib/python3.10/site-packages/pkg.py") is True

    def test_lock_file(self):
        assert is_skippable_path("package-lock.json") is True
        assert is_skippable_path("poetry.lock") is True

    def test_image_extensions(self):
        assert is_skippable_path("assets/logo.png") is True
        assert is_skippable_path("static/bg.jpg") is True

    def test_normal_source_file(self):
        assert is_skippable_path("src/main.py") is False

    def test_normal_config_file(self):
        assert is_skippable_path("package.json") is False

    def test_nested_normal_file(self):
        assert is_skippable_path("src/components/App.tsx") is False

    def test_ds_store(self):
        assert is_skippable_path(".DS_Store") is True

    def test_git_directory(self):
        assert is_skippable_path(".git/config") is True
