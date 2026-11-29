import pytest

from patchpilot.codebase.scanner import RepositoryScanner


def make_file(path, content="x", size=None):
    path.parent.mkdir(parents=True, exist_ok=True)
    if size is not None:
        path.write_bytes(b"a" * size)
    else:
        path.write_text(content, encoding="utf-8")


def test_scan_finds_regular_files(tmp_path):
    make_file(tmp_path / "main.py")
    make_file(tmp_path / "utils.py")

    scanner = RepositoryScanner(tmp_path)
    results = scanner.scan_relative()

    assert "main.py" in results
    assert "utils.py" in results


def test_scan_ignores_default_directories(tmp_path):
    make_file(tmp_path / "main.py")
    make_file(tmp_path / ".git" / "config")
    make_file(tmp_path / "node_modules" / "pkg" / "index.js")
    make_file(tmp_path / ".venv" / "lib" / "site.py")
    make_file(tmp_path / "__pycache__" / "main.cpython-311.pyc")

    scanner = RepositoryScanner(tmp_path)
    results = scanner.scan_relative()

    assert results == ["main.py"]


def test_scan_ignores_binary_and_lock_suffixes(tmp_path):
    make_file(tmp_path / "main.py")
    make_file(tmp_path / "compiled.pyc")
    make_file(tmp_path / "uv.lock")
    make_file(tmp_path / "library.dll")

    scanner = RepositoryScanner(tmp_path)
    results = scanner.scan_relative()

    assert results == ["main.py"]


def test_scan_ignores_oversized_files(tmp_path):
    make_file(tmp_path / "small.py", content="print(1)")
    make_file(tmp_path / "huge.py", size=50)

    scanner = RepositoryScanner(tmp_path, max_file_size_bytes=10)
    results = scanner.scan_relative()

    assert results == ["small.py"]


def test_scan_handles_nested_subdirectories(tmp_path):
    make_file(tmp_path / "src" / "patchpilot" / "tools" / "terminal.py")
    make_file(tmp_path / "tests" / "test_terminal.py")

    scanner = RepositoryScanner(tmp_path)
    results = scanner.scan_relative()

    assert "src/patchpilot/tools/terminal.py" in results
    assert "tests/test_terminal.py" in results


def test_scan_custom_ignore_dirs(tmp_path):
    make_file(tmp_path / "main.py")
    make_file(tmp_path / "scratch" / "notes.py")

    scanner = RepositoryScanner(tmp_path, ignore_dirs={"scratch"})
    results = scanner.scan_relative()

    assert results == ["main.py"]


def test_rejects_nonexistent_root(tmp_path):
    with pytest.raises(ValueError):
        RepositoryScanner(tmp_path / "does_not_exist")


def test_rejects_invalid_max_file_size(tmp_path):
    with pytest.raises(ValueError):
        RepositoryScanner(tmp_path, max_file_size_bytes=0)