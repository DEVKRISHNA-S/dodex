import pytest

from patchpilot.evaluation.metric import TaskResult, BenchmarkRunSummary
from patchpilot.evaluation.experiment_tracking import ExperimentTracker, ExperimentRecord


def make_summary(success_rate_results):
    """success_rate_results: list of bools, True=success."""
    results = [
        TaskResult(
            task_id=f"t{i}", success=success, attempts_used=1,
            duration_seconds=1.0, stop_reason="all_tests_passed" if success else "max_attempts_exhausted",
        )
        for i, success in enumerate(success_rate_results)
    ]
    return BenchmarkRunSummary(results=results)


def test_record_saves_and_returns_experiment(tmp_path):
    tracker = ExperimentTracker(tmp_path)
    summary = make_summary([True, True, False])

    record = tracker.record(label="baseline", summary=summary, model_name="model_a")

    assert record.label == "baseline"
    assert record.model_name == "model_a"
    assert record.summary_dict["success_rate"] == pytest.approx(2 / 3, abs = 1e-4)


def test_record_persists_to_disk(tmp_path):
    tracker = ExperimentTracker(tmp_path)
    summary = make_summary([True])

    record = tracker.record(label="baseline", summary=summary)

    saved_file = tmp_path / f"{record.experiment_id}.json"
    assert saved_file.exists()


def test_load_retrieves_saved_experiment(tmp_path):
    tracker = ExperimentTracker(tmp_path)
    summary = make_summary([True, False])
    original = tracker.record(label="baseline", summary=summary, notes="first run")

    loaded = tracker.load(original.experiment_id)

    assert loaded.experiment_id == original.experiment_id
    assert loaded.label == "baseline"
    assert loaded.notes == "first run"
    assert loaded.summary_dict["success_rate"] == 0.5


def test_load_missing_experiment_raises(tmp_path):
    tracker = ExperimentTracker(tmp_path)

    with pytest.raises(FileNotFoundError):
        tracker.load("does-not-exist")


def test_list_all_returns_every_recorded_experiment(tmp_path):
    tracker = ExperimentTracker(tmp_path)
    tracker.record(label="baseline", summary=make_summary([True]))
    tracker.record(label="experiment_2", summary=make_summary([False]))

    all_records = tracker.list_all()

    assert len(all_records) == 2
    labels = {r.label for r in all_records}
    assert labels == {"baseline", "experiment_2"}


def test_history_for_label_filters_correctly(tmp_path):
    tracker = ExperimentTracker(tmp_path)
    tracker.record(label="baseline", summary=make_summary([True]))
    tracker.record(label="baseline", summary=make_summary([True, True]))
    tracker.record(label="other", summary=make_summary([False]))

    history = tracker.history_for_label("baseline")

    assert len(history) == 2
    assert all(r.label == "baseline" for r in history)


def test_compare_success_rate_trend_returns_chronological_pairs(tmp_path):
    tracker = ExperimentTracker(tmp_path)
    tracker.record(label="baseline", summary=make_summary([False]))       # 0.0
    tracker.record(label="baseline", summary=make_summary([True, True]))  # 1.0

    trend = tracker.compare_success_rate_trend("baseline")

    assert len(trend) == 2
    rates = [rate for _, rate in trend]
    assert rates == [0.0, 1.0]


def test_compare_success_rate_trend_empty_for_unknown_label(tmp_path):
    tracker = ExperimentTracker(tmp_path)
    trend = tracker.compare_success_rate_trend("never_recorded")

    assert trend == []


def test_storage_dir_created_if_missing(tmp_path):
    storage_path = tmp_path / "nested" / "experiments"
    tracker = ExperimentTracker(storage_path)

    assert storage_path.is_dir()