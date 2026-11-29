from patchpilot.codebase.filters import FileFilter


ALL_FILES = [
    "main.py",
    "src/patchpilot/tools/terminal.py",
    "src/patchpilot/frontend/app.jsx",
    "src/patchpilot/frontend/app.test.jsx",
    "README.md",
    "pyproject.toml",
    "uv.lock",
    "tests/test_terminal.py",
    "docs/notes.txt",
]


def test_filter_keeps_only_known_languages_by_default():
    filt = FileFilter()
    result = filt.filter(ALL_FILES)

    assert "main.py" in result
    assert "src/patchpilot/tools/terminal.py" in result
    assert "src/patchpilot/frontend/app.jsx" in result
    assert "README.md" not in result
    assert "pyproject.toml" not in result
    assert "docs/notes.txt" not in result


def test_filter_restricts_to_requested_languages():
    filt = FileFilter(languages={"python"})
    result = filt.filter(ALL_FILES)

    assert "main.py" in result
    assert "src/patchpilot/tools/terminal.py" in result
    assert "src/patchpilot/frontend/app.jsx" not in result


def test_filter_include_config_files():
    filt = FileFilter(include_config_files=True)
    result = filt.filter(ALL_FILES)

    assert "pyproject.toml" in result


def test_filter_exclude_patterns():
    filt = FileFilter(exclude_patterns=["*.test.jsx", "tests/*"])
    result = filt.filter(ALL_FILES)

    assert "src/patchpilot/frontend/app.test.jsx" not in result
    assert "tests/test_terminal.py" not in result
    assert "main.py" in result


def test_filter_include_patterns_restrict_to_matches():
    filt = FileFilter(include_patterns=["src/*"])
    result = filt.filter(ALL_FILES)

    assert "src/patchpilot/tools/terminal.py" in result
    assert "main.py" not in result


def test_group_by_language():
    filt = FileFilter(include_config_files=True)
    grouped = filt.group_by_language(ALL_FILES)

    assert "main.py" in grouped["python"]
    assert "tests/test_terminal.py" in grouped["python"]
    assert "src/patchpilot/frontend/app.jsx" in grouped["javascript"]
    assert "pyproject.toml" in grouped["config"]


def test_filter_empty_input_returns_empty():
    filt = FileFilter()
    assert filt.filter([]) == []