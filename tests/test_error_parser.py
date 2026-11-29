from patchpilot.testing.error_parser import ErrorParser


ASSERTION_FAILURE_STDOUT = """
============================= FAILURES =============================
______________________________ test_two ______________________________

    def test_two():
>       assert 1 == 2
E       assert 1 == 2

tests/test_sample.py:7: AssertionError
=========================== short test summary info ===========================
FAILED tests/test_sample.py::test_two - assert 1 == 2
"""

EXCEPTION_FAILURE_STDOUT = """
============================= FAILURES =============================
______________________________ test_one ______________________________

    def test_one():
>       raise RuntimeError("boom")
E       RuntimeError: boom

tests/test_sample.py:3: RuntimeError
=========================== short test summary info ===========================
FAILED tests/test_sample.py::test_one - RuntimeError: boom
"""

MULTIPLE_FAILURES_STDOUT = """
============================= FAILURES =============================
______________________________ test_one ______________________________

    def test_one():
>       raise RuntimeError("boom")
E       RuntimeError: boom

tests/test_sample.py:3: RuntimeError
______________________________ test_two ______________________________

    def test_two():
>       assert 1 == 2
E       assert 1 == 2

tests/test_sample.py:7: AssertionError
=========================== short test summary info ===========================
FAILED tests/test_sample.py::test_one - RuntimeError: boom
FAILED tests/test_sample.py::test_two - assert 1 == 2
"""


def test_parse_single_assertion_failure():
    parser = ErrorParser()
    failures = parser.parse(
        ASSERTION_FAILURE_STDOUT,
        failed_node_ids=["tests/test_sample.py::test_two"],
    )

    assert len(failures) == 1
    failure = failures[0]
    assert failure.node_id == "tests/test_sample.py::test_two"
    assert failure.file_path == "tests/test_sample.py"
    assert failure.line_number == 7
    assert failure.exception_type == "AssertionError"
    assert failure.assertion_detail == "assert 1 == 2"


def test_parse_single_exception_failure():
    parser = ErrorParser()
    failures = parser.parse(
        EXCEPTION_FAILURE_STDOUT,
        failed_node_ids=["tests/test_sample.py::test_one"],
    )

    assert len(failures) == 1
    failure = failures[0]
    assert failure.exception_type == "RuntimeError"
    assert failure.exception_message == "boom"
    assert failure.line_number == 3


def test_parse_multiple_failures():
    parser = ErrorParser()
    failures = parser.parse(
        MULTIPLE_FAILURES_STDOUT,
        failed_node_ids=[
            "tests/test_sample.py::test_one",
            "tests/test_sample.py::test_two",
        ],
    )

    assert len(failures) == 2
    node_ids = [f.node_id for f in failures]
    assert "tests/test_sample.py::test_one" in node_ids
    assert "tests/test_sample.py::test_two" in node_ids


def test_parse_no_failures_returns_empty_list():
    parser = ErrorParser()
    failures = parser.parse("all tests passed, nothing to see here")

    assert failures == []


def test_raw_traceback_is_preserved():
    parser = ErrorParser()
    failures = parser.parse(
        ASSERTION_FAILURE_STDOUT,
        failed_node_ids=["tests/test_sample.py::test_two"],
    )

    assert "assert 1 == 2" in failures[0].raw_traceback


def test_to_dict_shape():
    parser = ErrorParser()
    failures = parser.parse(
        ASSERTION_FAILURE_STDOUT,
        failed_node_ids=["tests/test_sample.py::test_two"],
    )

    data = failures[0].to_dict()
    assert data["node_id"] == "tests/test_sample.py::test_two"
    assert data["exception_type"] == "AssertionError"
    assert "raw_traceback" in data