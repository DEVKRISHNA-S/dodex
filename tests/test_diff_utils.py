from patchpilot.api.diff_utils import build_attempt_diffs, build_unified_diff, diff_stats

BUGGY = "def add(a, b):\n    return a - b\n"
FIXED = "def add(a, b):\n    return a + b\n"


def test_identical_content_gives_empty_diff():
    assert build_unified_diff(BUGGY, BUGGY, "sample.py") == ""


def test_single_line_change_shows_markers():
    diff = build_unified_diff(BUGGY, FIXED, "sample.py")
    assert "--- a/sample.py" in diff
    assert "+++ b/sample.py" in diff
    assert "-    return a - b" in diff
    assert "+    return a + b" in diff


def test_no_trailing_newline_does_not_merge_lines():
    diff = build_unified_diff("x = 1", "x = 2", "f.py")
    assert "-x = 1" in diff.splitlines()
    assert "+x = 2" in diff.splitlines()


def test_stats_for_single_line_change():
    assert diff_stats(BUGGY, FIXED) == {"additions": 1, "deletions": 1}


def test_stats_ignore_file_header_lines():
    stats = diff_stats("a\n", "a\nb\nc\n")
    assert stats == {"additions": 2, "deletions": 0}


def test_new_file_is_all_additions():
    stats = diff_stats("", "line1\nline2\n")
    assert stats == {"additions": 2, "deletions": 0}


def test_build_attempt_diffs_maps_each_attempt():
    attempts = [
        {
            "attempt_number": 1,
            "target_file": "sample.py",
            "original_content": BUGGY,
            "new_content": FIXED,
        },
        {
            "attempt_number": 2,
            "target_file": "other.py",
            "original_content": "a = 1\n",
            "new_content": "a = 1\nb = 2\n",
        },
    ]
    results = build_attempt_diffs(attempts)
    assert len(results) == 2
    assert results[0]["attempt_number"] == 1
    assert results[0]["target_file"] == "sample.py"
    assert "+    return a + b" in results[0]["diff"]
    assert (results[0]["additions"], results[0]["deletions"]) == (1, 1)
    assert (results[1]["additions"], results[1]["deletions"]) == (1, 0)


def test_attempts_without_content_give_empty_diff():
    results = build_attempt_diffs([{"attempt_number": 1, "target_file": "sample.py"}])
    assert results[0]["diff"] == ""
    assert results[0]["additions"] == 0
    assert results[0]["deletions"] == 0