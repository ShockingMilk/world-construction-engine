"""Task store, hardware detection, and CLI tests."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from worldengine.cli import main
from worldengine.hardware import inspect_hardware
from worldengine.storage import StorageLayout
from worldengine.tasks import TaskStore


def test_task_creation(tmp_path: Path) -> None:
    store = TaskStore(tmp_path / "tasks.sqlite3")

    task = store.create_task(
        name="Create world blueprint",
        description="Initial construction task",
        payload={"world_id": "test-world"},
    )

    assert task.name == "Create world blueprint"
    assert task.status == "queued"
    assert task.payload["world_id"] == "test-world"


def test_task_dependencies(tmp_path: Path) -> None:
    store = TaskStore(tmp_path / "tasks.sqlite3")

    first = store.create_task("Create terrain")
    second = store.create_task(
        "Generate vegetation",
        dependencies=[first.id],
    )

    assert store.dependencies(second.id) == [first.id]


def test_task_cannot_run_before_dependencies_complete(
    tmp_path: Path,
) -> None:
    store = TaskStore(tmp_path / "tasks.sqlite3")

    first = store.create_task("Create terrain")
    second = store.create_task(
        "Generate vegetation",
        dependencies=[first.id],
    )

    with pytest.raises(ValueError):
        store.set_status(second.id, "running")


def test_task_can_run_after_dependencies_complete(
    tmp_path: Path,
) -> None:
    store = TaskStore(tmp_path / "tasks.sqlite3")

    first = store.create_task("Create terrain")
    second = store.create_task(
        "Generate vegetation",
        dependencies=[first.id],
    )

    store.set_status(first.id, "running")
    store.set_status(first.id, "completed")

    updated = store.set_status(second.id, "running")

    assert updated.status == "running"


def test_task_rejects_invalid_transition(tmp_path: Path) -> None:
    store = TaskStore(tmp_path / "tasks.sqlite3")
    task = store.create_task("Test task")

    with pytest.raises(ValueError):
        store.set_status(task.id, "completed")


def test_task_rejects_unknown_dependency(tmp_path: Path) -> None:
    store = TaskStore(tmp_path / "tasks.sqlite3")

    with pytest.raises(ValueError):
        store.create_task(
            "Invalid task",
            dependencies=["does-not-exist"],
        )


def test_task_rejects_duplicate_dependencies(tmp_path: Path) -> None:
    store = TaskStore(tmp_path / "tasks.sqlite3")
    dependency = store.create_task("Dependency")

    with pytest.raises(ValueError):
        store.create_task(
            "Invalid task",
            dependencies=[dependency.id, dependency.id],
        )


def test_task_checkpoint(tmp_path: Path) -> None:
    store = TaskStore(tmp_path / "tasks.sqlite3")
    task = store.create_task("Generate terrain")

    checkpoint = store.save_checkpoint(
        task.id,
        "terrain-stage-1",
        {"progress": 50},
    )

    latest = store.latest_checkpoint(task.id)

    assert latest is not None
    assert latest.id == checkpoint.id
    assert latest.payload["progress"] == 50


def test_task_list_filtering(tmp_path: Path) -> None:
    store = TaskStore(tmp_path / "tasks.sqlite3")

    queued = store.create_task("Queued task")
    running = store.create_task("Running task")
    store.set_status(running.id, "running")

    queued_tasks = store.list_tasks(status="queued")

    assert len(queued_tasks) == 1
    assert queued_tasks[0].id == queued.id


def test_hardware_detection(settings) -> None:
    layout = StorageLayout.from_settings(settings)
    report = inspect_hardware(layout)

    assert report.operating_system
    assert report.architecture
    assert report.logical_cpu_count is not None


def test_cli_initialization(
    settings_root: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    config_path = settings_root / "config" / "engine.local.yaml"

    result = main(["--config", str(config_path), "init"])

    assert result == 0

    output = capsys.readouterr().out
    assert "workspace initialized" in output

    assert (settings_root / ".wce" / "workspace" / "state").is_dir()


def test_cli_inspect(
    settings_root: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    config_path = settings_root / "config" / "engine.local.yaml"

    result = main(["--config", str(config_path), "inspect"])

    assert result == 0

    output = capsys.readouterr().out
    report = json.loads(output)

    assert "operating_system" in report
    assert "architecture" in report


def test_cli_blueprint_validation(
    project_root: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    blueprint_path = (
        project_root / "examples" / "blueprints" / "minimal-world.yaml"
    )

    result = main(["validate-blueprint", str(blueprint_path)])

    assert result == 0
    assert "validation successful" in capsys.readouterr().out