"""Tests for construction-plan orchestration."""

from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest

from worldengine.artifacts import ArtifactStore
from worldengine.blueprints import load_blueprint
from worldengine.construction import ConstructionManager
from worldengine.planning import plan_blueprint
from worldengine.tasks import TaskStore


@pytest.fixture
def construction_setup(tmp_path: Path):
    """Create an example plan and isolated persistent task store."""

    project_root = Path(__file__).resolve().parents[1]
    blueprint_path = project_root / "examples" / "blueprints" / "minimal-world.yaml"

    blueprint = load_blueprint(blueprint_path)
    plan = plan_blueprint(blueprint)

    database_path = tmp_path / "workspace" / "tasks.sqlite3"
    task_store = TaskStore(database_path)
    manager = ConstructionManager(task_store)

    return database_path, plan, task_store, manager


def test_import_plan_creates_one_task_per_step(
    construction_setup,
) -> None:
    _, plan, task_store, manager = construction_setup

    result = manager.import_plan(plan)

    assert result.plan_id == plan.id
    assert result.blueprint_id == plan.blueprint_id
    assert result.tasks_created == len(plan.steps)
    assert result.tasks_reused == 0
    assert result.task_count == len(plan.steps)
    assert len(task_store.list_tasks()) == len(plan.steps)


def test_reimporting_plan_reuses_existing_tasks(
    construction_setup,
) -> None:
    _, plan, task_store, manager = construction_setup

    first = manager.import_plan(plan)
    second = manager.import_plan(plan)

    assert first.task_ids == second.task_ids
    assert first.tasks_created == len(plan.steps)
    assert second.tasks_created == 0
    assert second.tasks_reused == len(plan.steps)
    assert len(task_store.list_tasks()) == len(plan.steps)


def test_import_preserves_plan_dependencies(
    construction_setup,
) -> None:
    _, plan, task_store, manager = construction_setup

    result = manager.import_plan(plan)

    for step in plan.steps:
        task_id = result.task_ids[step.id]
        expected_dependencies = {
            result.task_ids[dependency_id] for dependency_id in step.dependencies
        }

        actual_dependencies = set(task_store.dependencies(task_id))

        assert actual_dependencies == expected_dependencies


def test_task_payload_preserves_construction_provenance(
    construction_setup,
) -> None:
    _, plan, task_store, manager = construction_setup

    result = manager.import_plan(plan)

    for step in plan.steps:
        task = task_store.get_task(result.task_ids[step.id])
        identity = task.payload["construction"]

        assert identity["plan_id"] == plan.id
        assert identity["blueprint_id"] == plan.blueprint_id
        assert identity["blueprint_fingerprint"] == (plan.blueprint_fingerprint)
        assert identity["step_id"] == step.id
        assert identity["domain"] == step.domain
        assert identity["target_id"] == step.target_id
        assert identity["artifact_type"] == step.artifact_type
        assert identity["input_fingerprint"] == step.input_fingerprint


def test_task_store_enforces_construction_dependencies(
    construction_setup,
) -> None:
    _, plan, task_store, manager = construction_setup

    result = manager.import_plan(plan)

    terrain_step = next(step for step in plan.steps if step.domain == "terrain")
    foundation_step = next(
        step for step in plan.steps if step.domain == "world" and step.id.endswith(":foundation")
    )

    terrain_task_id = result.task_ids[terrain_step.id]
    foundation_task_id = result.task_ids[foundation_step.id]

    with pytest.raises(
        ValueError,
        match="dependencies must be completed",
    ):
        task_store.set_status(terrain_task_id, "running")

    task_store.set_status(foundation_task_id, "running")
    task_store.set_status(foundation_task_id, "completed")

    terrain_task = task_store.set_status(
        terrain_task_id,
        "running",
    )

    assert terrain_task.status == "running"


def test_plan_task_mapping_survives_manager_restart(
    construction_setup,
) -> None:
    database_path, plan, _, manager = construction_setup

    original = manager.import_plan(plan)

    restarted_store = TaskStore(database_path)
    restarted_manager = ConstructionManager(restarted_store)

    recovered_mapping = restarted_manager.get_plan_task_ids(plan.id)
    recovered_tasks = restarted_manager.get_plan_tasks(plan.id)

    assert recovered_mapping == original.task_ids
    assert len(recovered_tasks) == len(plan.steps)


def test_import_recovers_task_when_mapping_was_not_saved(
    construction_setup,
) -> None:
    database_path, plan, task_store, manager = construction_setup

    original = manager.import_plan(plan)
    step_id = plan.steps[0].id

    with sqlite3.connect(database_path) as connection:
        connection.execute(
            """
            DELETE FROM construction_plan_tasks
            WHERE plan_id = ? AND step_id = ?
            """,
            (plan.id, step_id),
        )

    recovered = manager.import_plan(plan)

    assert recovered.task_ids == original.task_ids
    assert recovered.tasks_created == 0
    assert recovered.tasks_reused == len(plan.steps)
    assert len(task_store.list_tasks()) == len(plan.steps)


def test_unknown_plan_mapping_raises_key_error(
    construction_setup,
) -> None:
    _, _, _, manager = construction_setup

    with pytest.raises(KeyError, match="Unknown construction plan"):
        manager.get_plan_task_ids("missing-plan")


def test_artifact_store_and_construction_manager_share_database(
    construction_setup,
) -> None:
    database_path, plan, task_store, manager = construction_setup

    # Initializing the artifact store must not disturb task or plan data.
    ArtifactStore(database_path)

    result = manager.import_plan(plan)

    assert result.tasks_created == len(plan.steps)
    assert len(task_store.list_tasks()) == len(plan.steps)

    # Reopening both stores must preserve their shared database.
    reopened_tasks = TaskStore(database_path)
    reopened_manager = ConstructionManager(reopened_tasks)

    assert reopened_manager.get_plan_task_ids(plan.id) == result.task_ids
