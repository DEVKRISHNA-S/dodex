from patchpilot.evaluation.metric import TaskResult, BenchmarkRunSummary
from patchpilot.evaluation.failure_analysis import PipelineFailureAnalyzer


def make_result(task_id, success, stop_reason):
    return TaskResult(
        task_id=task_id,
        success=success,
        attempts_used=1 if success else 3,
        duration_seconds=1.0,
        stop_reason=stop_reason,
    )


def test_analyze_returns_empty_report_for_all_successes():
    summary = BenchmarkRunSummary(results=[
        make_result("t1", True, "all_tests_passed"),
        make_result("t2", True, "all_tests_passed"),
    ])
    analyzer = PipelineFailureAnalyzer()
    report = analyzer.analyze(summary)

    assert report.total_failures == 0
    assert report.categories == []
    assert report.most_common_reason() is None


def test_analyze_groups_single_failure_category():
    summary = BenchmarkRunSummary(results=[
        make_result("t1", True, "all_tests_passed"),
        make_result("t2", False, "max_attempts_exhausted"),
    ])
    analyzer = PipelineFailureAnalyzer()
    report = analyzer.analyze(summary)

    assert report.total_failures == 1
    assert len(report.categories) == 1
    assert report.categories[0].stop_reason == "max_attempts_exhausted"
    assert report.categories[0].task_ids == ["t2"]


def test_analyze_groups_multiple_categories_and_sorts_by_count():
    summary = BenchmarkRunSummary(results=[
        make_result("t1", False, "max_attempts_exhausted"),
        make_result("t2", False, "max_attempts_exhausted"),
        make_result("t3", False, "unparseable_failure"),
    ])
    analyzer = PipelineFailureAnalyzer()
    report = analyzer.analyze(summary)

    assert report.total_failures == 3
    assert report.categories[0].stop_reason == "max_attempts_exhausted"
    assert report.categories[0].count == 2
    assert report.categories[1].stop_reason == "unparseable_failure"
    assert report.categories[1].count == 1


def test_analyze_normalizes_dynamic_suffix_in_repair_generation_failed():
    summary = BenchmarkRunSummary(results=[
        make_result("t1", False, "repair_generation_failed: Invalid JSON in repair response"),
        make_result("t2", False, "repair_generation_failed: No JSON object found"),
    ])
    analyzer = PipelineFailureAnalyzer()
    report = analyzer.analyze(summary)

    assert len(report.categories) == 1  # both normalize to the same bucket
    assert report.categories[0].stop_reason == "repair_generation_failed"
    assert report.categories[0].count == 2


def test_most_common_reason_picks_highest_count():
    summary = BenchmarkRunSummary(results=[
        make_result("t1", False, "max_attempts_exhausted"),
        make_result("t2", False, "max_attempts_exhausted"),
        make_result("t3", False, "unparseable_failure"),
    ])
    analyzer = PipelineFailureAnalyzer()
    report = analyzer.analyze(summary)

    assert report.most_common_reason() == "max_attempts_exhausted"


def test_guidance_for_known_reason():
    analyzer = PipelineFailureAnalyzer()
    guidance = analyzer.guidance_for("max_attempts_exhausted")

    assert "converge" in guidance.lower()


def test_guidance_for_unknown_reason_returns_fallback():
    analyzer = PipelineFailureAnalyzer()
    guidance = analyzer.guidance_for("some_future_stop_reason")

    assert "no specific guidance" in guidance.lower()


def test_guidance_for_normalizes_dynamic_suffix():
    analyzer = PipelineFailureAnalyzer()
    guidance = analyzer.guidance_for("repair_generation_failed: some specific error text")

    assert "json" in guidance.lower() or "approval" in guidance.lower()


def test_to_dict_shape():
    summary = BenchmarkRunSummary(results=[
        make_result("t1", False, "max_attempts_exhausted"),
    ])
    analyzer = PipelineFailureAnalyzer()
    report = analyzer.analyze(summary)
    data = report.to_dict()

    assert data["total_failures"] == 1
    assert data["most_common_reason"] == "max_attempts_exhausted"
    assert len(data["categories"]) == 1