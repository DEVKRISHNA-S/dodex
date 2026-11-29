from patchpilot.codebase.context import ContextSelector, _extract_keywords


def test_extract_keywords_filters_stopwords_and_short_words():
    keywords = _extract_keywords("Fix the bug in the search function")

    assert "search" in keywords
    assert "function" in keywords
    assert "the" not in keywords
    assert "in" not in keywords
    assert "fix" not in keywords
    assert "bug" not in keywords


def test_select_scores_file_path_match():
    files = {
        "src/patchpilot/tools/search.py": "def unrelated():\n    pass\n",
        "src/patchpilot/tools/terminal.py": "def unrelated():\n    pass\n",
    }
    selector = ContextSelector()
    results = selector.select("fix the search tool", files)

    paths = [r.file_path for r in results]
    assert "src/patchpilot/tools/search.py" in paths
    assert "src/patchpilot/tools/terminal.py" not in paths


def test_select_scores_symbol_name_match():
    files = {
        "src/patchpilot/tools/utils.py": (
            "def calculate_total(items):\n"
            "    return sum(items)\n"
            "\n"
            "def unrelated():\n"
            "    pass\n"
        ),
    }
    selector = ContextSelector()
    results = selector.select("the calculate_total function returns wrong value", files)

    assert len(results) == 1
    matched_names = [s.name for s in results[0].matched_symbols]
    assert "calculate_total" in matched_names
    assert "unrelated" not in matched_names


def test_select_excludes_zero_score_files():
    files = {
        "src/patchpilot/tools/search.py": "def search_code():\n    pass\n",
        "src/patchpilot/tools/terminal.py": "def run_command():\n    pass\n",
    }
    selector = ContextSelector()
    results = selector.select("completely unrelated banana topic", files)

    assert results == []


def test_select_respects_top_n():
    files = {
        f"module_search_{i}.py": "def search():\n    pass\n"
        for i in range(5)
    }
    selector = ContextSelector()
    results = selector.select("search", files, top_n=2)

    assert len(results) == 2


def test_select_sorts_by_score_descending():
    files = {
        "search_search_search.py": "def search():\n    pass\n",  # high path score
        "other.py": "def unrelated():\n    pass\n",
        "search.py": "def unrelated_fn():\n    pass\n",  # lower path score
    }
    selector = ContextSelector()
    results = selector.select("search", files)

    scores = [r.score for r in results]
    assert scores == sorted(scores, reverse=True)


def test_select_handles_non_python_files_gracefully():
    files = {
        "README.md": "This document explains the search feature.\n",
    }
    selector = ContextSelector()
    results = selector.select("search feature", files)

    assert len(results) == 1
    assert results[0].matched_symbols == []  # no symbol extraction for non-.py


def test_select_empty_files_returns_empty():
    selector = ContextSelector()
    results = selector.select("search", {})

    assert results == []