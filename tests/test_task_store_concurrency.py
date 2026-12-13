"""Concurrency tests for SQLite-backed task persistence."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Barrier

import pytest

from worldengine.tasks import TaskStore


def test_concurrent_task_transitions_are_serialized(
    tmp_path: Path,
) -> None:
    database = tmp_path / "tasks.sqlite3"

    first_store = TaskStore(database)
    second_store = TaskStore(database)

    task = first_store.create_task("Concurrent transition test")
    barrier = Barrier(2)

    def transition(store: TaskStore, status: str) -> str:
        barrier.wait()

        try:
            return store.set_status(task.id, status).status
        except ValueError:
            return "rejected"

    with ThreadPoolExecutor(max_workers=2) as executor:
        first = executor.submit(transition, first_store, "running")
        second = executor.submit(transition, second_store, "blocked")

        results = [first.result(), second.result()]

    assert results.count("rejected") == 1
    assert results.count("running") + results.count("blocked") == 1

    final_task = first_store.get_task(task.id)

    assert final_task.status in {"running", "blocked"}


def test_concurrent_task_creation_preserves_all_records(
    tmp_path: Path,
) -> None:
    database = tmp_path / "tasks.sqlite3"

    first_store = TaskStore(database)
    second_store = TaskStore(database)

    barrier = Barrier(2)

    def create(store: TaskStore, name: str) -> str:
        barrier.wait()
        return store.create_task(name).id

    with ThreadPoolExecutor(max_workers=2) as executor:
        first = executor.submit(create, first_store, "Concurrent task A")
        second = executor.submit(create, second_store, "Concurrent task B")

        task_ids = {first.result(), second.result()}

    assert len(task_ids) == 2

    tasks = first_store.list_tasks()

    assert task_ids.issubset({task.id for task in tasks})


def test_failed_task_creation_rolls_back_task_and_dependencies(
    tmp_path: Path,
) -> None:
    store = TaskStore(tmp_path / "tasks.sqlite3")

    dependency = store.create_task("Existing dependency")

    with pytest.raises(ValueError, match="Unknown task dependency"):
        store.create_task(
            "Invalid dependent task",
            dependencies=[
                dependency.id,
                "missing-dependency",
            ],
        )

    tasks = store.list_tasks()

    assert [task.id for task in tasks] == [dependency.id]
    assert store.dependencies(dependency.id) == []
