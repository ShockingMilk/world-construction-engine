"""Application service and application context tests."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import yaml

from worldengine.application import create_application_context
from worldengine.application.services import RegistryService
from worldengine.validation import ValidationContract


def write_blueprint(
    path: Path,
    *,
    regions: list[dict[str, Any]] | None = None,
) -> Path:
    """Write a small valid blueprint for application tests."""

    document = {
        "schema_version": "1.0",
        "id": "application-service-test",
        "name": "Application Service Test",
        "description": "Temporary application service test world.",
        "units": "metric",
        "regions": regions or [],
        "rules": {"gravity_m_s2": 9.81},
        "metadata": {"test": True},
    }

    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        yaml.safe_dump(document, sort_keys=False),
        encoding="utf-8",
    )

    return path


def sample_region(
    region_id: str,
    name: str,
    biome: str,
) -> dict[str, Any]:
    return {
        "id": region_id,
        "name": name,
        "biome": biome,
        "description": f"Test region: {name}.",
        "elevation_min_m": 100,
        "elevation_max_m": 700,
        "metadata": {"test": True},
    }


def test_application_context_is_lazy(settings) -> None:
    context = create_application_context(settings)
    database_path = context.storage_layout.state_root / "tasks.sqlite3"

    assert not database_path.exists()

    blueprint_path = write_blueprint(
        settings.project_root / "temporary" / "world.yaml",
        regions=[
            sample_region(
                "central-plains",
                "Central Plains",
                "grassland",
            )
        ],
    )

    plan = context.planning_service.create_from_file(blueprint_path)

    assert plan.blueprint_id == "application-service-test"
    assert plan.steps
    assert not database_path.exists()


def test_application_context_reuses_service_instances(settings) -> None:
    context = create_application_context(settings)

    assert context.task_service is context.task_service
    assert context.blueprint_service is context.blueprint_service
    assert context.planning_service is context.planning_service
    assert context.construction_service is context.construction_service
    assert context.artifact_service is context.artifact_service


def test_workspace_service_initializes_storage(settings) -> None:
    context = create_application_context(settings)

    layout = context.workspace_service.initialize()

    assert layout.workspace_root.is_dir()
    assert layout.state_root.is_dir()
    assert layout.logs_root.is_dir()
    assert layout.temporary_root.is_dir()
    assert layout.data_root.is_dir()

    assert (layout.state_root / "tasks.sqlite3").is_file()


def test_workspace_service_inspects_hardware(settings) -> None:
    context = create_application_context(settings)

    report = context.workspace_service.inspect()

    assert report.operating_system
    assert report.architecture
    assert report.logical_cpu_count is not None
    assert "operating_system" in report.to_dict()


def test_blueprint_service_loads_and_validates(settings) -> None:
    context = create_application_context(settings)

    path = write_blueprint(
        settings.project_root / "blueprints" / "valid.yaml",
        regions=[
            sample_region(
                "central-plains",
                "Central Plains",
                "grassland",
            )
        ],
    )

    blueprint = context.blueprint_service.load(path)
    validated = context.blueprint_service.validate(path)

    assert blueprint.id == "application-service-test"
    assert len(blueprint.regions) == 1
    assert validated == blueprint


def test_planning_service_creates_deterministic_plan(settings) -> None:
    context = create_application_context(settings)

    path = write_blueprint(
        settings.project_root / "blueprints" / "planning.yaml",
        regions=[
            sample_region(
                "central-plains",
                "Central Plains",
                "grassland",
            )
        ],
    )

    first = context.planning_service.create_from_file(path)
    second = context.planning_service.create_from_file(path)

    assert first.id == second.id
    assert first.blueprint_fingerprint == second.blueprint_fingerprint
    assert [step.id for step in first.steps] == [step.id for step in second.steps]


def test_task_service_manages_tasks_and_checkpoints(settings) -> None:
    context = create_application_context(settings)
    service = context.task_service

    first = service.create(
        "Prepare terrain",
        description="Prepare the terrain specification.",
        payload={"region_id": "central-plains"},
    )

    second = service.create(
        "Prepare environment",
        dependencies=[first.id],
    )

    assert service.get(first.id).name == "Prepare terrain"
    assert service.dependencies(second.id) == [first.id]

    first = service.set_status(first.id, "running")
    assert first.status == "running"

    first = service.set_status(first.id, "completed")
    assert first.status == "completed"

    second = service.set_status(second.id, "running")
    assert second.status == "running"

    checkpoint = service.save_checkpoint(
        second.id,
        "environment-stage-1",
        {"progress": 50},
    )

    latest = service.latest_checkpoint(second.id)

    assert latest is not None
    assert latest.id == checkpoint.id
    assert latest.payload["progress"] == 50

    assert len(service.list()) == 2


def test_registry_service_loads_all_registry_documents(
    tmp_path: Path,
) -> None:
    registry_dir = tmp_path / "registry"
    registry_dir.mkdir()

    for name, kind in (
        ("tools", "tool"),
        ("models", "model"),
        ("datasets", "dataset"),
    ):
        (registry_dir / f"{name}.yaml").write_text(
            yaml.safe_dump(
                {
                    "kind": kind,
                    "schema_version": "1.0",
                    "entries": [],
                }
            ),
            encoding="utf-8",
        )

    service = RegistryService(registry_dir)
    registries = service.load_all()

    assert set(registries) == {"tools", "models", "datasets"}
    assert all(not registry.entries for registry in registries.values())


def test_construction_service_imports_lists_and_inspects(
    settings,
) -> None:
    context = create_application_context(settings)

    blueprint_path = write_blueprint(
        settings.project_root / "blueprints" / "construction.yaml",
        regions=[
            sample_region(
                "central-plains",
                "Central Plains",
                "grassland",
            )
        ],
    )

    result = context.construction_service.import_blueprint(blueprint_path)

    assert result.blueprint_id == "application-service-test"
    assert result.task_count == 4
    assert result.tasks_created == 4

    listing = context.construction_service.list_plan_tasks(result.plan_id)
    inspection = context.construction_service.inspect_plan(result.plan_id)

    assert listing["task_count"] == 4
    assert len(listing["tasks"]) == 4

    assert inspection["plan_id"] == result.plan_id
    assert inspection["plan"]["blueprint_id"] == "application-service-test"
    assert len(inspection["tasks"]) == 4
    assert inspection["artifact_ids"] == {}
    assert inspection["reconciliations"] == []


def test_construction_service_reconciles_blueprint_versions(
    settings,
) -> None:
    context = create_application_context(settings)

    old_path = write_blueprint(
        settings.project_root / "blueprints" / "old.yaml",
        regions=[
            sample_region(
                "central-plains",
                "Central Plains",
                "grassland",
            )
        ],
    )

    new_path = write_blueprint(
        settings.project_root / "blueprints" / "new.yaml",
        regions=[
            sample_region(
                "central-plains",
                "Central Plains",
                "grassland",
            ),
            sample_region(
                "northern-highlands",
                "Northern Highlands",
                "alpine",
            ),
        ],
    )

    imported = context.construction_service.import_blueprint(old_path)

    impact, reconciliation = context.construction_service.reconcile_blueprints(
        old_path,
        new_path,
    )

    assert reconciliation.old_plan_id == imported.plan_id
    assert reconciliation.tasks_reused > 0
    assert reconciliation.tasks_created > 0
    assert impact.new_plan_id == reconciliation.new_plan_id

    inspection = context.construction_service.inspect_plan(reconciliation.new_plan_id)

    assert inspection["plan_id"] == reconciliation.new_plan_id
    assert inspection["reconciliations"]


def test_artifact_service_registers_and_validates_artifacts(
    settings,
) -> None:
    context = create_application_context(settings)

    blueprint_path = write_blueprint(
        settings.project_root / "blueprints" / "artifact.yaml",
        regions=[
            sample_region(
                "central-plains",
                "Central Plains",
                "grassland",
            )
        ],
    )

    imported = context.construction_service.import_blueprint(blueprint_path)
    plan = context.planning_service.create_from_file(blueprint_path)

    terrain_step = next(step for step in plan.steps if step.domain == "terrain")

    artifact = context.artifact_service.register(
        plan_id=imported.plan_id,
        step_id=terrain_step.id,
        artifact_type=terrain_step.artifact_type,
        relative_path="terrain/central-plains.json",
        source_fingerprint=terrain_step.input_fingerprint,
        sha256_digest="a" * 64,
        media_type="application/json",
        provenance={
            "source": "application-service-test",
            "plan_id": imported.plan_id,
        },
        metadata={"test": True},
    )

    assert artifact.status == "registered"

    contract = ValidationContract(
        id="application-service-terrain-v1",
        artifact_type="terrain-specification",
        required_fields=(
            "region_id",
            "biome",
            "elevation_min_m",
            "elevation_max_m",
        ),
        field_types={
            "region_id": "string",
            "biome": "string",
            "elevation_min_m": "number",
            "elevation_max_m": "number",
        },
        numeric_ranges={
            "elevation_min_m": (None, None),
            "elevation_max_m": (None, None),
        },
    )

    validation = context.artifact_service.validate(
        artifact.id,
        {
            "region_id": "central-plains",
            "biome": "grassland",
            "elevation_min_m": 100,
            "elevation_max_m": 700,
        },
        contract,
    )

    assert validation.passed
    assert context.artifact_service.get(artifact.id).status == "validated"

    history = context.artifact_service.validation_history(artifact.id)

    assert len(history) == 1
    assert history[0].passed

    listed = context.artifact_service.list(
        status="validated",
        plan_id=imported.plan_id,
    )

    assert [item.id for item in listed] == [artifact.id]


def test_cli_uses_application_services(
    settings_root: Path,
    capsys,
) -> None:
    from worldengine.cli import main

    config_path = settings_root / "config" / "engine.local.yaml"

    blueprint_path = write_blueprint(
        settings_root / "blueprints" / "cli.yaml",
        regions=[
            sample_region(
                "central-plains",
                "Central Plains",
                "grassland",
            )
        ],
    )

    result = main(
        [
            "--config",
            str(config_path),
            "construct",
            "import",
            str(blueprint_path),
        ]
    )

    assert result == 0

    imported = json.loads(capsys.readouterr().out)
    assert imported["message"] == "Construction plan imported successfully."
    assert imported["task_count"] == 4

    result = main(
        [
            "--config",
            str(config_path),
            "construct",
            "inspect",
            imported["plan_id"],
        ]
    )

    assert result == 0

    inspection = json.loads(capsys.readouterr().out)
    assert inspection["plan_id"] == imported["plan_id"]
    assert len(inspection["tasks"]) == 4
