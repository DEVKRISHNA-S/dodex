import pytest

from patchpilot.evaluation.benchmark import (
    BenchmarkTask,
    BenchmarkDataset,
    default_benchmark_tasks,
)


def make_task(task_id="task_1", category="general", difficulty="easy"):
    return BenchmarkTask(
        task_id=task_id,
        description="A test task",
        source_file_name="sample.py",
        broken_source="def foo():\n    return 1\n",
        test_file_name="test_sample.py",
        test_source="from sample import foo\n\ndef test_foo():\n    assert foo() == 2\n",
        reference_fixed_source="def foo():\n    return 2\n",
        category=category,
        difficulty=difficulty,
    )


def test_add_and_get_task():
    dataset = BenchmarkDataset()
    dataset.add(make_task("task_1"))

    retrieved = dataset.get("task_1")
    assert retrieved.task_id == "task_1"


def test_add_duplicate_task_id_raises():
    dataset = BenchmarkDataset()
    dataset.add(make_task("task_1"))

    with pytest.raises(ValueError):
        dataset.add(make_task("task_1"))


def test_get_missing_task_raises():
    dataset = BenchmarkDataset()

    with pytest.raises(KeyError):
        dataset.get("does_not_exist")


def test_by_category_filters_correctly():
    dataset = BenchmarkDataset()
    dataset.add(make_task("task_1", category="off_by_one"))
    dataset.add(make_task("task_2", category="wrong_operator"))

    results = dataset.by_category("off_by_one")
    assert len(results) == 1
    assert results[0].task_id == "task_1"


def test_by_difficulty_filters_correctly():
    dataset = BenchmarkDataset()
    dataset.add(make_task("task_1", difficulty="easy"))
    dataset.add(make_task("task_2", difficulty="hard"))

    results = dataset.by_difficulty("hard")
    assert len(results) == 1
    assert results[0].task_id == "task_2"


def test_len_and_iteration():
    dataset = BenchmarkDataset()
    dataset.add(make_task("task_1"))
    dataset.add(make_task("task_2"))

    assert len(dataset) == 2
    assert {t.task_id for t in dataset} == {"task_1", "task_2"}


def test_materialize_writes_files_to_disk(tmp_path):
    dataset = BenchmarkDataset()
    task = make_task("task_1")
    dataset.add(task)

    project_dir = tmp_path / "project"
    dataset.materialize(task, project_dir)

    assert (project_dir / "sample.py").exists()
    assert (project_dir / "sample.py").read_text(encoding="utf-8") == task.broken_source
    assert (project_dir / "tests" / "test_sample.py").exists()
    assert (project_dir / "conftest.py").exists()


def test_default_benchmark_tasks_are_valid_and_unique():
    tasks = default_benchmark_tasks()
    dataset = BenchmarkDataset()

    for task in tasks:
        dataset.add(task)  # raises if any duplicate task_id exists

    assert len(dataset) == len(tasks)
    assert len(dataset) >= 4


def test_to_dict_shape():
    task = make_task("task_1", category="off_by_one", difficulty="medium")
    data = task.to_dict()

    assert data["task_id"] == "task_1"
    assert data["category"] == "off_by_one"
    assert data["difficulty"] == "medium"
    assert "broken_source" not in data  # to_dict is a summary, not full dump