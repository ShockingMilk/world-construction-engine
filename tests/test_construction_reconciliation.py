"""Tests for construction-plan reconciliation."""

from __future__ import annotations

import sqlite3
from dataclasses import replace
from pathlib import Path

import pytest

from worldengine.artifacts import ArtifactStore
from worldengine.blueprints import load_blueprint
from worldengine.construction import ConstructionManager
from worldengine.planning import plan_blueprint
from worldengine.tasks import TaskStore


@pytest.fixture
def reconciliation_setup(tmp_path: Path):
    """Create two blueprint versions and an isolated construction database."""

    project_root = Path(__file__).resolve().parents[1]
    blueprint_path = project_root / "examples" / "blueprints" / "minimal-world.yaml"

    original_blueprint = load_blueprint(blueprint_path)
    original_plan = plan_blueprint(original_blueprint)

    database_path = tmp_path / "workspace" / "tasks.sqlite3"
    task_store = TaskStore(database_path)
    artifact_store = ArtifactStore(database_path)
    manager = ConstructionManager(task_store, artifact_store)

    imported = manager.import_plan(original_plan)

    return {
        "database_path": database_path,
        "blueprint": original_blueprint,
        "plan": original_plan,
        "task_store": task_store,
        "artifact_store": artifact_store,
        "manager": manager,
        "imported": imported,
    }


def _change_central_plains_biome(blueprint):
    """Return a blueprint with a changed Central Plains biome."""

    document = blueprint.model_dump(mode="json")

    for region in document["regions"]:
        if region["id"] == "central-plains":
            region["biome"] = (
                "temperate-forest" if region["biome"] != "temperate-forest" else "grassland"
            )
            break
    else:
        raise AssertionError("Central Plains region was not found.")

    return type(blueprint).model_validate(document)


def _change_northern_highlands_biome(blueprint):
    """Return a blueprint with a changed Northern Highlands biome."""

    document = blueprint.model_dump(mode="json")

    for region in document["regions"]:
        if region["id"] == "northern-highlands":
            region["biome"] = (
                "temperate-forest" if region["biome"] != "temperate-forest" else "grassland"
            )
            break
    else:
        raise AssertionError("Northern Highlands region was not found.")

    return type(blueprint).model_validate(document)


def _remove_northern_highlands(blueprint):
    """Return a blueprint with Northern Highlands removed."""

    document = blueprint.model_dump(mode="json")
    document["regions"] = [
        region for region in document["regions"] if region["id"] != "northern-highlands"
    ]

    return type(blueprint).model_validate(document)


def _add_southern_marsh(blueprint):
    """Return a blueprint with a new Southern Marsh region."""

    document = blueprint.model_dump(mode="json")
    new_region = dict(document["regions"][0])
    new_region["id"] = "southern-marsh"
    new_region["name"] = "Southern Marsh"
    document["regions"].append(new_region)

    return type(blueprint).model_validate(document)


def _register_artifacts(
    artifact_store: ArtifactStore,
    plan,
) -> dict[str, str]:
    """Register one representative artifact for every plan step."""

    artifact_ids: dict[str, str] = {}

    for step in plan.steps:
        artifact = artifact_store.register_artifact(
            plan_id=plan.id,
            step_id=step.id,
            artifact_type=step.artifact_type,
            relative_path=("artifacts/" + step.id.replace(":", "-") + ".json"),
            source_fingerprint=step.input_fingerprint,
            provenance={
                "generator": "reconciliation-test",
                "plan_id": plan.id,
                "step_id": step.id,
            },
            metadata={"test_artifact": True},
        )

        artifact_ids[step.id] = artifact.id

    return artifact_ids


def test_reconciliation_reuses_unchanged_tasks(
    reconciliation_setup,
) -> None:
    context = reconciliation_setup

    new_blueprint = _change_central_plains_biome(context["blueprint"])
    new_plan = plan_blueprint(new_blueprint)

    result = context["manager"].reconcile_plans(
        context["plan"],
        new_plan,
    )

    old_ids = context["imported"].task_ids

    assert result.new_plan_id == new_plan.id
    assert result.new_plan_id != result.old_plan_id
    assert result.tasks_created == 3
    assert result.tasks_reused == 3
    assert result.task_count == len(new_plan.steps)

    # The world foundation and Northern Highlands work remain unchanged.
    assert (
        result.task_ids["world:example-world:foundation"]
        == old_ids["world:example-world:foundation"]
    )

    for step_id in (
        "region:example-world:northern-highlands:terrain",
        "region:example-world:northern-highlands:environment",
    ):
        assert result.task_ids[step_id] == old_ids[step_id]

    # Central Plains and world integration receive new task records.
    for step_id in (
        "region:example-world:central-plains:terrain",
        "region:example-world:central-plains:environment",
        "world:example-world:integration",
    ):
        assert result.task_ids[step_id] != old_ids[step_id]


def test_reconciliation_preserves_completed_unaffected_tasks(
    reconciliation_setup,
) -> None:
    context = reconciliation_setup
    task_store = context["task_store"]

    old_foundation_id = context["imported"].task_ids["world:example-world:foundation"]

    task_store.set_status(old_foundation_id, "running")
    completed = task_store.set_status(old_foundation_id, "completed")

    new_plan = plan_blueprint(_change_central_plains_biome(context["blueprint"]))

    result = context["manager"].reconcile_plans(
        context["plan"],
        new_plan,
    )

    reused_foundation_id = result.task_ids["world:example-world:foundation"]
    reused_foundation = task_store.get_task(reused_foundation_id)

    assert reused_foundation_id == old_foundation_id
    assert reused_foundation.status == "completed"
    assert reused_foundation.created_at == completed.created_at


def test_old_plan_and_task_history_remain_available(
    reconciliation_setup,
) -> None:
    context = reconciliation_setup

    old_plan = context["plan"]
    old_ids = context["imported"].task_ids

    new_plan = plan_blueprint(_change_central_plains_biome(context["blueprint"]))

    context["manager"].reconcile_plans(old_plan, new_plan)

    old_mapping = context["manager"].get_plan_task_ids(old_plan.id)
    new_mapping = context["manager"].get_plan_task_ids(new_plan.id)

    assert old_mapping == old_ids
    assert len(old_mapping) == len(old_plan.steps)
    assert len(new_mapping) == len(new_plan.steps)

    # Unchanged tasks can be referenced by both plan versions.
    assert (
        old_mapping["world:example-world:foundation"]
        == new_mapping["world:example-world:foundation"]
    )

    # Changed tasks retain their original historical records.
    for step_id in (
        "region:example-world:central-plains:terrain",
        "region:example-world:central-plains:environment",
    ):
        assert old_mapping[step_id] != new_mapping[step_id]

    assert len(context["task_store"].list_tasks()) == 9


def test_reconciliation_reuses_matching_artifacts_and_stales_changed_ones(
    reconciliation_setup,
) -> None:
    context = reconciliation_setup
    artifact_store = context["artifact_store"]
    manager = context["manager"]

    old_artifacts = _register_artifacts(
        artifact_store,
        context["plan"],
    )

    new_plan = plan_blueprint(_change_central_plains_biome(context["blueprint"]))

    result = manager.reconcile_plans(
        context["plan"],
        new_plan,
    )

    assert result.artifacts_reused == 3
    assert result.artifacts_marked_stale == 3

    new_artifact_mapping = manager.get_plan_artifact_ids(new_plan.id)

    for step_id in (
        "world:example-world:foundation",
        "region:example-world:northern-highlands:terrain",
        "region:example-world:northern-highlands:environment",
    ):
        assert old_artifacts[step_id] in new_artifact_mapping[step_id]
        assert artifact_store.get_artifact(old_artifacts[step_id]).status == "registered"

    for step_id in (
        "region:example-world:central-plains:terrain",
        "region:example-world:central-plains:environment",
        "world:example-world:integration",
    ):
        assert old_artifacts[step_id] not in new_artifact_mapping.get(
            step_id,
            [],
        )
        assert artifact_store.get_artifact(old_artifacts[step_id]).status == "stale"

    # Historical artifact records are retained.
    assert len(artifact_store.list_artifacts(plan_id=context["plan"].id)) == 6


def test_reconciliation_is_idempotent(
    reconciliation_setup,
) -> None:
    context = reconciliation_setup

    new_plan = plan_blueprint(_change_central_plains_biome(context["blueprint"]))

    first = context["manager"].reconcile_plans(
        context["plan"],
        new_plan,
    )
    second = context["manager"].reconcile_plans(
        context["plan"],
        new_plan,
    )

    assert first.task_ids == second.task_ids
    assert second.tasks_created == 0
    assert second.tasks_reused == len(new_plan.steps)
    assert len(context["task_store"].list_tasks()) == 9


def test_reconciliation_reports_removed_region_steps(
    reconciliation_setup,
) -> None:
    context = reconciliation_setup

    new_blueprint = _remove_northern_highlands(context["blueprint"])
    new_plan = plan_blueprint(new_blueprint)

    result = context["manager"].reconcile_plans(
        context["plan"],
        new_plan,
    )

    assert result.tasks_reused == 3
    assert result.tasks_created == 1

    assert set(result.obsolete_step_ids) == {
        "region:example-world:northern-highlands:terrain",
        "region:example-world:northern-highlands:environment",
    }

    assert "region:example-world:northern-highlands:terrain" not in result.task_ids

    # The previous tasks are retained in the old plan.
    old_mapping = context["manager"].get_plan_task_ids(context["plan"].id)
    assert "region:example-world:northern-highlands:terrain" in old_mapping


def test_reconciliation_marks_removed_region_artifacts_stale(
    reconciliation_setup,
) -> None:
    context = reconciliation_setup
    artifact_store = context["artifact_store"]

    old_artifacts = _register_artifacts(
        artifact_store,
        context["plan"],
    )

    new_plan = plan_blueprint(_remove_northern_highlands(context["blueprint"]))

    result = context["manager"].reconcile_plans(
        context["plan"],
        new_plan,
    )

    assert result.artifacts_marked_stale == 3

    for step_id in (
        "region:example-world:northern-highlands:terrain",
        "region:example-world:northern-highlands:environment",
    ):
        assert artifact_store.get_artifact(old_artifacts[step_id]).status == "stale"

    # Integration changes because its input set changes.
    assert (
        artifact_store.get_artifact(old_artifacts["world:example-world:integration"]).status
        == "stale"
    )


def test_plan_metadata_is_stored_independently_of_tasks(
    reconciliation_setup,
) -> None:
    context = reconciliation_setup

    metadata = context["manager"].get_plan_metadata(context["plan"].id)

    assert metadata["plan_id"] == context["plan"].id
    assert metadata["blueprint_id"] == context["plan"].blueprint_id
    assert metadata["blueprint_name"] == context["plan"].blueprint_name
    assert metadata["blueprint_fingerprint"] == context["plan"].blueprint_fingerprint
    assert metadata["plan"]["steps"] == [step.to_dict() for step in context["plan"].steps]


def test_reconciliation_rejects_different_blueprint_ids(
    reconciliation_setup,
) -> None:
    context = reconciliation_setup

    incompatible_plan = replace(
        context["plan"],
        id="different-world-plan",
        blueprint_id="different-world",
    )

    with pytest.raises(
        ValueError,
        match="different blueprint IDs",
    ):
        context["manager"].reconcile_plans(
            context["plan"],
            incompatible_plan,
        )


def test_reconciliation_rejects_unimported_old_plan(
    reconciliation_setup,
) -> None:
    context = reconciliation_setup

    other_plan = replace(
        context["plan"],
        id="unimported-plan",
    )

    with pytest.raises(
        KeyError,
        match="has not been imported",
    ):
        context["manager"].reconcile_plans(
            other_plan,
            context["plan"],
        )


def test_existing_plan_identity_cannot_be_reused_with_different_data(
    reconciliation_setup,
) -> None:
    context = reconciliation_setup

    conflicting_plan = replace(
        context["plan"],
        blueprint_fingerprint="f" * 64,
    )

    with pytest.raises(
        ValueError,
        match="different blueprint data",
    ):
        context["manager"].import_plan(conflicting_plan)


def test_legacy_task_mapping_schema_is_migrated(
    tmp_path: Path,
) -> None:
    """Verify existing unique task mappings migrate into the new table."""

    project_root = Path(__file__).resolve().parents[1]
    blueprint = load_blueprint(project_root / "examples" / "blueprints" / "minimal-world.yaml")
    plan = plan_blueprint(blueprint)

    database_path = tmp_path / "legacy" / "tasks.sqlite3"
    task_store = TaskStore(database_path)

    first_step = plan.steps[0]
    task = task_store.create_task(
        name=first_step.title,
        description=first_step.description,
        payload={
            "construction": {
                "plan_id": plan.id,
                "step_id": first_step.id,
                "input_fingerprint": first_step.input_fingerprint,
            }
        },
    )

    with sqlite3.connect(database_path) as connection:
        connection.executescript(
            """
            CREATE TABLE construction_plans (
                plan_id TEXT PRIMARY KEY,
                blueprint_id TEXT NOT NULL,
                blueprint_fingerprint TEXT NOT NULL,
                schema_version TEXT NOT NULL,
                imported_at TEXT NOT NULL
            );

            CREATE TABLE construction_plan_tasks (
                plan_id TEXT NOT NULL,
                step_id TEXT NOT NULL,
                task_id TEXT NOT NULL UNIQUE,
                PRIMARY KEY (plan_id, step_id),
                FOREIGN KEY (plan_id)
                    REFERENCES construction_plans(plan_id)
                    ON DELETE CASCADE,
                FOREIGN KEY (task_id)
                    REFERENCES tasks(id)
                    ON DELETE CASCADE
            );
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

        connection.execute(
            """
            INSERT INTO construction_plan_tasks (
                plan_id,
                step_id,
                task_id
            )
            VALUES (?, ?, ?)
            """,
            (plan.id, first_step.id, task.id),
        )

    manager = ConstructionManager(task_store)

    migrated = manager.get_plan_task_ids(plan.id)

    assert migrated == {first_step.id: task.id}

    # The remaining steps can be imported without losing the old mapping.
    result = manager.import_plan(plan)

    assert result.task_ids[first_step.id] == task.id
    assert result.tasks_created == len(plan.steps) - 1


def test_new_plan_versions_can_reference_the_same_task(
    reconciliation_setup,
) -> None:
    context = reconciliation_setup

    new_plan = plan_blueprint(_change_central_plains_biome(context["blueprint"]))

    context["manager"].reconcile_plans(
        context["plan"],
        new_plan,
    )

    old_mapping = context["manager"].get_plan_task_ids(context["plan"].id)
    new_mapping = context["manager"].get_plan_task_ids(new_plan.id)

    shared_task_id = old_mapping["world:example-world:foundation"]

    assert new_mapping["world:example-world:foundation"] == shared_task_id

    with sqlite3.connect(context["database_path"]) as connection:
        rows = connection.execute(
            """
            SELECT plan_id, step_id
            FROM construction_plan_task_links
            WHERE task_id = ?
            ORDER BY plan_id
            """,
            (shared_task_id,),
        ).fetchall()

    assert len(rows) == 2
    assert {row[0] for row in rows} == {
        context["plan"].id,
        new_plan.id,
    }


def test_reconciliation_creates_work_for_added_region(
    reconciliation_setup,
) -> None:
    context = reconciliation_setup

    new_blueprint = _add_southern_marsh(context["blueprint"])
    new_plan = plan_blueprint(new_blueprint)

    result = context["manager"].reconcile_plans(
        context["plan"],
        new_plan,
    )

    assert result.tasks_created == 3
    assert result.tasks_reused == 5

    assert "region:example-world:southern-marsh:terrain" in result.task_ids
    assert "region:example-world:southern-marsh:environment" in result.task_ids

    # The old regions and world foundation are reused.
    assert (
        result.task_ids["world:example-world:foundation"]
        == context["imported"].task_ids["world:example-world:foundation"]
    )


def test_reconciliation_history_is_persisted(
    reconciliation_setup,
) -> None:
    context = reconciliation_setup

    new_plan = plan_blueprint(_change_central_plains_biome(context["blueprint"]))

    context["manager"].reconcile_plans(
        context["plan"],
        new_plan,
    )

    old_history = context["manager"].get_plan_reconciliations(context["plan"].id)
    new_history = context["manager"].get_plan_reconciliations(new_plan.id)

    assert len(old_history) == 1
    assert len(new_history) == 1

    record = new_history[0]

    assert record["old_plan_id"] == context["plan"].id
    assert record["new_plan_id"] == new_plan.id
    assert record["summary"]["tasks_created"] == 3

    # The relationship remains available after reopening the stores.
    reopened_store = TaskStore(context["database_path"])
    reopened_manager = ConstructionManager(reopened_store)

    assert reopened_manager.get_plan_reconciliations(new_plan.id) == new_history


def test_artifacts_remain_discoverable_across_three_plan_generations(
    reconciliation_setup,
) -> None:
    """Artifacts owned by A remain reusable when reconciling B into C."""

    context = reconciliation_setup
    manager = context["manager"]
    artifact_store = context["artifact_store"]
    original_plan = context["plan"]

    original_artifacts = _register_artifacts(
        artifact_store,
        original_plan,
    )

    # A -> B: change Central Plains. Three unaffected artifacts are linked
    # to B while retaining their original ownership under A.
    blueprint_b = _change_central_plains_biome(context["blueprint"])
    plan_b = plan_blueprint(blueprint_b)

    result_ab = manager.reconcile_plans(
        original_plan,
        plan_b,
    )

    assert result_ab.artifacts_reused == 3
    assert result_ab.artifacts_marked_stale == 3

    associations_b = manager.get_plan_artifact_ids(plan_b.id)

    expected_reused_steps = {
        "world:example-world:foundation",
        "region:example-world:northern-highlands:terrain",
        "region:example-world:northern-highlands:environment",
    }

    assert set(associations_b) == expected_reused_steps

    # B -> C: add a region without changing the steps whose artifacts were
    # reused from A. This specifically exercises discovery through B's
    # association records rather than ArtifactStore's original plan_id.
    blueprint_c = _add_southern_marsh(blueprint_b)
    plan_c = plan_blueprint(blueprint_c)

    result_bc = manager.reconcile_plans(
        plan_b,
        plan_c,
    )

    assert result_bc.artifacts_reused == 3
    assert result_bc.artifacts_marked_stale == 0

    associations_c = manager.get_plan_artifact_ids(plan_c.id)

    for step_id in expected_reused_steps:
        artifact_id = original_artifacts[step_id]

        assert artifact_id in associations_b[step_id]
        assert artifact_id in associations_c[step_id]

        # The artifact remains owned by A. Reconciliation must not rewrite
        # its original provenance to B or C.
        artifact = artifact_store.get_artifact(artifact_id)
        assert artifact.plan_id == original_plan.id
        assert artifact.status == "registered"


def test_three_generation_artifact_reconciliation_is_idempotent(
    reconciliation_setup,
) -> None:
    context = reconciliation_setup
    manager = context["manager"]
    artifact_store = context["artifact_store"]

    original_plan = context["plan"]
    _register_artifacts(artifact_store, original_plan)

    plan_b = plan_blueprint(_change_central_plains_biome(context["blueprint"]))
    manager.reconcile_plans(original_plan, plan_b)

    plan_c = plan_blueprint(_add_southern_marsh(_change_central_plains_biome(context["blueprint"])))

    first = manager.reconcile_plans(plan_b, plan_c)
    second = manager.reconcile_plans(plan_b, plan_c)

    assert first.artifacts_reused == 3
    assert second.artifacts_reused == 3
    assert second.artifacts_marked_stale == 0

    first_associations = manager.get_plan_artifact_ids(plan_c.id)
    second_associations = manager.get_plan_artifact_ids(plan_c.id)

    assert first_associations == second_associations

    # The database primary key prevents duplicate plan/step/artifact links.
    with sqlite3.connect(context["database_path"]) as connection:
        rows = connection.execute(
            """
            SELECT plan_id, step_id, artifact_id, COUNT(*)
            FROM construction_plan_artifacts
            GROUP BY plan_id, step_id, artifact_id
            HAVING COUNT(*) > 1
            """
        ).fetchall()

    assert rows == []


def test_artifact_association_rejects_a_different_step(
    reconciliation_setup,
) -> None:
    context = reconciliation_setup
    plan = context["plan"]
    artifact_store = context["artifact_store"]
    manager = context["manager"]

    artifacts = _register_artifacts(artifact_store, plan)

    first_step = plan.steps[0]
    another_step = next(step for step in plan.steps if step.id != first_step.id)

    with pytest.raises(
        ValueError,
        match="Artifact step identity",
    ):
        manager._link_artifact(
            plan.id,
            another_step.id,
            artifacts[first_step.id],
        )

    assert manager.get_plan_artifact_ids(plan.id) == {}


def test_artifact_association_rejects_a_different_source_fingerprint(
    reconciliation_setup,
) -> None:
    context = reconciliation_setup
    plan = context["plan"]
    artifact_store = context["artifact_store"]
    manager = context["manager"]

    step = plan.steps[0]

    artifact = artifact_store.register_artifact(
        plan_id=plan.id,
        step_id=step.id,
        artifact_type=step.artifact_type,
        relative_path="artifacts/incorrect-source.json",
        source_fingerprint="0" * 64,
        provenance={"generator": "reconciliation-test"},
        metadata={"test_artifact": True},
    )

    with pytest.raises(
        ValueError,
        match="source fingerprint",
    ):
        manager._link_artifact(
            plan.id,
            step.id,
            artifact.id,
        )

    assert manager.get_plan_artifact_ids(plan.id) == {}


def test_artifact_association_rejects_a_different_artifact_type(
    reconciliation_setup,
) -> None:
    context = reconciliation_setup
    plan = context["plan"]
    artifact_store = context["artifact_store"]
    manager = context["manager"]

    step = plan.steps[0]

    artifact = artifact_store.register_artifact(
        plan_id=plan.id,
        step_id=step.id,
        artifact_type="incorrect-artifact-type",
        relative_path="artifacts/incorrect-type.json",
        source_fingerprint=step.input_fingerprint,
        provenance={"generator": "reconciliation-test"},
        metadata={"test_artifact": True},
    )

    with pytest.raises(
        ValueError,
        match="Artifact type",
    ):
        manager._link_artifact(
            plan.id,
            step.id,
            artifact.id,
        )

    assert manager.get_plan_artifact_ids(plan.id) == {}


def test_artifact_association_is_idempotent(
    reconciliation_setup,
) -> None:
    context = reconciliation_setup
    plan = context["plan"]
    artifact_store = context["artifact_store"]
    manager = context["manager"]

    artifacts = _register_artifacts(artifact_store, plan)
    step = plan.steps[0]
    artifact_id = artifacts[step.id]

    assert (
        manager._link_artifact(
            plan.id,
            step.id,
            artifact_id,
        )
        is True
    )

    assert (
        manager._link_artifact(
            plan.id,
            step.id,
            artifact_id,
        )
        is False
    )

    assert manager.get_plan_artifact_ids(plan.id) == {step.id: [artifact_id]}
