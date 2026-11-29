from patchpilot.testing.error_parser import ParsedFailure
from patchpilot.testing.failure_analysis import FailureAnalyzer


def make_failure(**overrides):
    defaults = dict(
        node_id="tests/test_sample.py::test_one",
        exception_type=None,
        exception_message=None,
        file_path="tests/test_sample.py",
        line_number=7,
        assertion_detail=None,
        raw_traceback="",
    )
    defaults.update(overrides)
    return ParsedFailure(**defaults)


def test_assertion_mismatch_classified_correctly():
    failure = make_failure(
        exception_type="AssertionError",
        assertion_detail="assert 1 == 2",
    )
    analyzer = FailureAnalyzer()
    analysis = analyzer.analyze(failure)

    assert analysis.category == "assertion_mismatch"
    assert analysis.confidence == "high"
    assert "assert 1 == 2" in analysis.summary
    assert analysis.likely_location == "tests/test_sample.py:7"


def test_structural_error_classified_correctly():
    failure = make_failure(
        exception_type="ImportError",
        exception_message="No module named 'foo'",
    )
    analyzer = FailureAnalyzer()
    analysis = analyzer.analyze(failure)

    assert analysis.category == "structural_error"
    assert analysis.confidence == "high"
    assert "syntax/import" in analysis.suggested_focus


def test_contract_error_classified_correctly():
    failure = make_failure(
        exception_type="TypeError",
        exception_message="unsupported operand type(s)",
    )
    analyzer = FailureAnalyzer()
    analysis = analyzer.analyze(failure)

    assert analysis.category == "contract_error"
    assert analysis.confidence == "medium"


def test_unknown_exception_type_classified_as_unknown():
    failure = make_failure(
        exception_type="SomeCustomError",
        exception_message="weird thing happened",
    )
    analyzer = FailureAnalyzer()
    analysis = analyzer.analyze(failure)

    assert analysis.category == "unknown_exception"
    assert analysis.confidence == "low"


def test_missing_exception_type_classified_as_unknown_low_confidence():
    failure = make_failure(exception_type=None)
    analyzer = FailureAnalyzer()
    analysis = analyzer.analyze(failure)

    assert analysis.category == "unknown_exception"
    assert analysis.confidence == "low"
    assert analysis.likely_location == "tests/test_sample.py:7"


def test_likely_location_none_when_file_path_missing():
    failure = make_failure(file_path=None, line_number=None, exception_type="AssertionError")
    analyzer = FailureAnalyzer()
    analysis = analyzer.analyze(failure)

    assert analysis.likely_location is None


def test_analyze_all_processes_multiple_failures():
    failures = [
        make_failure(node_id="a", exception_type="AssertionError", assertion_detail="assert False"),
        make_failure(node_id="b", exception_type="ImportError"),
    ]
    analyzer = FailureAnalyzer()
    analyses = analyzer.analyze_all(failures)

    assert len(analyses) == 2
    assert analyses[0].node_id == "a"
    assert analyses[1].node_id == "b"


def test_group_by_category():
    failures = [
        make_failure(node_id="a", exception_type="AssertionError", assertion_detail="assert False"),
        make_failure(node_id="b", exception_type="AssertionError", assertion_detail="assert True"),
        make_failure(node_id="c", exception_type="ImportError"),
    ]
    analyzer = FailureAnalyzer()
    analyses = analyzer.analyze_all(failures)
    grouped = analyzer.group_by_category(analyses)

    assert len(grouped["assertion_mismatch"]) == 2
    assert len(grouped["structural_error"]) == 1


def test_to_dict_shape():
    failure = make_failure(exception_type="AssertionError", assertion_detail="assert 1 == 2")
    analyzer = FailureAnalyzer()
    analysis = analyzer.analyze(failure)

    data = analysis.to_dict()
    assert data["category"] == "assertion_mismatch"
    assert data["confidence"] == "high"
    assert "summary" in data
    assert "suggested_focus" in data