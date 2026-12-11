"""Project-scoped construction planning and reconciliation tests."""

from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Any

import pytest
import yaml

from worldengine.application import create_application_context
from worldengine.blueprints import load_blueprint
from worldengine.construction import ConstructionManager
from worldengine.planning import plan_blueprint
from worldengine.tasks import TaskStore


def write_blueprint(path: Path, *, name: str = "Shared World") -> Path:
    """Write a minimal valid blueprint for project isolation tests."""

    document: dict[str, Any] = {
        "schema_version": "1.0",
        "id": "shared-world",
        "name": name,
        "description": "A blueprint shared by independent projects.",
        "units": "metric",
        "regions": [],
        "rules": {"gravity_m_s2": 9.81},
        "metadata": {},
    }

    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        yaml.safe_dump(document, sort_keys=False),
        encoding="utf-8",
    )
    return path


def test_unscoped_plan_identity_remains_unchanged(tmp_path: Path) -> None:
    path = write_blueprint(tmp_path / "world.yaml")
    blueprint = load_blueprint(path)

    plan = plan_blueprint(blueprint)

    assert plan.project_id is None
    assert plan.id == f"{blueprint.id}-{plan.blueprint_fingerprint[:12]}"
    assert plan.to_dict()["project_id"] is None


def test_identical_blueprints_in_different_projects_get_distinct_plan_ids(
    tmp_path: Path,
) -> None:
    path = write_blueprint(tmp_path / "world.yaml")
    blueprint = load_blueprint(path)

    first = plan_blueprint(blueprint, project_id="project-one")
    second = plan_blueprint(blueprint, project_id="project-two")

    assert first.blueprint_id == second.blueprint_id
    assert first.blueprint_fingerprint == second.blueprint_fingerprint
    assert first.id != second.id
    assert first.id.startswith("project:project-one:")
    assert second.id.startswith("project:project-two:")
    assert first.project_id == "project-one"
    assert second.project_id == "project-two"

    # Project scoping must not change the blueprint-derived construction work.
    assert [step.id for step in first.steps] == [step.id for step in second.steps]
    assert [step.input_fingerprint for step in first.steps] == [
        step.input_fingerprint for step in second.steps
    ]


def test_project_id_must_not_be_blank(tmp_path: Path) -> None:
    path = write_blueprint(tmp_path / "world.yaml")
    blueprint = load_blueprint(path)

    with pytest.raises(ValueError, match="Project ID cannot be empty"):
        plan_blueprint(blueprint, project_id="   ")


def test_same_blueprint_can_be_imported_into_two_projects_without_task_collision(
    tmp_path: Path,
) -> None:
    path = write_blueprint(tmp_path / "world.yaml")
    blueprint = load_blueprint(path)

    database_path = tmp_path / "workspace" / "tasks.sqlite3"
    task_store = TaskStore(database_path)
    manager = ConstructionManager(task_store)

    first_plan = plan_blueprint(blueprint, project_id="project-one")
    second_plan = plan_blueprint(blueprint, project_id="project-two")

    first_result = manager.import_plan(first_plan)
    second_result = manager.import_plan(second_plan)

    assert first_result.plan_id != second_result.plan_id
    assert first_result.tasks_created == len(first_plan.steps)
    assert second_result.tasks_created == len(second_plan.steps)
    assert set(first_result.task_ids.values()).isdisjoint(second_result.task_ids.values())

    first_metadata = manager.get_plan_metadata(first_plan.id)
    second_metadata = manager.get_plan_metadata(second_plan.id)

    assert first_metadata["project_id"] == "project-one"
    assert second_metadata["project_id"] == "project-two"

    for task_id in first_result.task_ids.values():
        task = task_store.get_task(task_id)
        assert task.payload["construction"]["project_id"] == "project-one"

    for task_id in second_result.task_ids.values():
        task = task_store.get_task(task_id)
        assert task.payload["construction"]["project_id"] == "project-two"


def test_reconciliation_rejects_plans_from_different_projects(
    tmp_path: Path,
) -> None:
    path = write_blueprint(tmp_path / "world.yaml")
    blueprint = load_blueprint(path)

    database_path = tmp_path / "workspace" / "tasks.sqlite3"
    manager = ConstructionManager(TaskStore(database_path))

    first_plan = plan_blueprint(blueprint, project_id="project-one")
    second_plan = plan_blueprint(blueprint, project_id="project-two")

    manager.import_plan(first_plan)

    with pytest.raises(
        ValueError,
        match="different projects",
    ):
        manager.reconcile_plans(first_plan, second_plan)

    with pytest.raises(
        KeyError,
        match="Unknown construction plan",
    ):
        manager.get_plan_metadata(second_plan.id)


def test_same_project_reconciliation_is_allowed(tmp_path: Path) -> None:
    old_path = write_blueprint(
        tmp_path / "old.yaml",
        name="Shared World",
    )
    new_path = write_blueprint(
        tmp_path / "new.yaml",
        name="Shared World Revised",
    )

    old_blueprint = load_blueprint(old_path)
    new_blueprint = load_blueprint(new_path)

    database_path = tmp_path / "workspace" / "tasks.sqlite3"
    manager = ConstructionManager(TaskStore(database_path))

    old_plan = plan_blueprint(old_blueprint, project_id="project-one")
    new_plan = plan_blueprint(new_blueprint, project_id="project-one")

    manager.import_plan(old_plan)
    result = manager.reconcile_plans(old_plan, new_plan)

    assert result.old_plan_id == old_plan.id
    assert result.new_plan_id == new_plan.id
    assert manager.get_plan_metadata(new_plan.id)["project_id"] == "project-one"


def test_legacy_plan_database_migrates_project_id_as_null(
    tmp_path: Path,
) -> None:
    path = write_blueprint(tmp_path / "world.yaml")
    blueprint = load_blueprint(path)
    plan = plan_blueprint(blueprint)

    database_path = tmp_path / "workspace" / "tasks.sqlite3"
    TaskStore(database_path)

    # Recreate the pre-project-scoping plan table before the manager starts.
    with sqlite3.connect(database_path) as connection:
        connection.execute(
            """
            CREATE TABLE construction_plans (
                plan_id TEXT PRIMARY KEY,
                blueprint_id TEXT NOT NULL,
                blueprint_fingerprint TEXT NOT NULL,
                schema_version TEXT NOT NULL,
                imported_at TEXT NOT NULL
            )
            """
        )
        connection.execute(
            """
            INSERT INTO construction_plans (
                plan_id,
                blueprint_id,
                blueprint_fingerprint,
                schema_version,
                imported_at
            )
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                plan.id,
                plan.blueprint_id,
                plan.blueprint_fingerprint,
                plan.schema_version,
                "2026-01-01T00:00:00+00:00",
            ),
        )

    manager = ConstructionManager(TaskStore(database_path))

    with sqlite3.connect(database_path) as connection:
        columns = {
            row[1] for row in connection.execute("PRAGMA table_info(construction_plans)").fetchall()
        }
        row = connection.execute(
            "SELECT project_id FROM construction_plans WHERE plan_id = ?",
            (plan.id,),
        ).fetchone()

    assert "project_id" in columns
    assert row == (None,)

    # The existing unscoped identity remains importable after migration.
    result = manager.import_plan(plan)
    assert result.plan_id == plan.id
    assert manager.get_plan_metadata(plan.id)["project_id"] is None


def test_planning_and_construction_services_accept_project_id(settings) -> None:
    context = create_application_context(settings)

    blueprint_path = write_blueprint(settings.project_root / "blueprints" / "project-scoped.yaml")

    plan = context.planning_service.create_from_file(
        blueprint_path,
        project_id="service-project",
    )

    assert plan.project_id == "service-project"
    assert plan.id.startswith("project:service-project:")

    imported = context.construction_service.import_blueprint(
        blueprint_path,
        project_id="service-project",
    )

    assert imported.plan_id == plan.id
    assert (
        context.construction_service.get_plan_metadata(imported.plan_id)["project_id"]
        == "service-project"
    )
