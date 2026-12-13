"""Tests for typed persistence-backed application service contracts."""

from __future__ import annotations

from pathlib import Path

from worldengine.application import (
    ArtifactContract,
    ArtifactContractAdapter,
    ArtifactListContract,
    AssetContract,
    AssetContractAdapter,
    AssetListContract,
    AssetVerificationContract,
    CheckpointContract,
    ProjectContractAdapter,
    ProjectExportContract,
    ProjectImportContract,
    ProjectInspectionContract,
    ProjectTransferContractAdapter,
    TaskContract,
    TaskContractAdapter,
    TaskDependenciesContract,
    TaskListContract,
    create_application_context,
)
from worldengine.projects.models import ProjectMetadata
from worldengine.validation import ValidationContract


def test_task_contract_adapter_covers_persistent_task_operations(
    settings,
) -> None:
    context = create_application_context(settings)
    adapter = TaskContractAdapter(context.task_service)

    created = adapter.create(
        "Prepare terrain",
        description="Prepare the initial terrain data.",
        payload={"region": "north"},
    )

    assert isinstance(created, TaskContract)
    assert created.status == "queued"
    assert created.payload == {"region": "north"}

    retrieved = adapter.get(created.id)
    assert retrieved == created

    dependencies = adapter.dependencies(created.id)
    assert isinstance(dependencies, TaskDependenciesContract)
    assert dependencies.dependencies == ()

    checkpoint = adapter.save_checkpoint(
        created.id,
        "initial-review",
        {"reviewed": True},
    )

    assert isinstance(checkpoint, CheckpointContract)
    assert checkpoint.task_id == created.id
    assert checkpoint.payload == {"reviewed": True}
    assert adapter.latest_checkpoint(created.id) == checkpoint

    listing = adapter.list(status="queued")
    assert isinstance(listing, TaskListContract)
    assert listing.task_count == 1
    assert listing.tasks[0].id == created.id

    updated = adapter.set_status(created.id, "failed")
    assert updated.status == "failed"
    assert adapter.list(status="queued").task_count == 0


def test_artifact_contract_adapter_covers_lifecycle_and_validation(
    settings,
) -> None:
    context = create_application_context(settings)
    adapter = ArtifactContractAdapter(context.artifact_service)

    artifact = adapter.register(
        plan_id="plan-001",
        step_id="step-001",
        artifact_type="world-specification",
        relative_path="world/specification.json",
        source_fingerprint="a" * 64,
        provenance={"generator": "test"},
        metadata={"revision": 1},
    )

    assert isinstance(artifact, ArtifactContract)
    assert artifact.status == "registered"

    retrieved = adapter.get(artifact.id)
    assert retrieved == artifact

    listing = adapter.list(plan_id="plan-001")
    assert isinstance(listing, ArtifactListContract)
    assert listing.artifact_count == 1

    validation_contract = ValidationContract(
        id="world-specification-v1",
        artifact_type="world-specification",
        required_fields=("name",),
        field_types={"name": "string"},
    )

    result = adapter.validate(
        artifact.id,
        {"name": "Example World"},
        validation_contract,
    )

    assert result.passed is True
    assert result.contract_id == validation_contract.id
    assert result.issues == ()

    history = adapter.validation_history(artifact.id)
    assert len(history) == 1
    assert history[0].passed is True

    approved = adapter.set_status(artifact.id, "approved")
    assert approved.status == "approved"

    stale = adapter.mark_stale(artifact.id)
    assert stale.status == "stale"


def test_project_contract_adapter_returns_typed_results(
    settings,
    tmp_path: Path,
) -> None:
    context = create_application_context(settings)
    adapter = ProjectContractAdapter(context.project_service)

    project_path = tmp_path / "contract-project"

    created = adapter.create(
        project_path,
        name="Contract Project",
        description="Project adapter test.",
    )

    assert created.project_id
    assert created.name == "Contract Project"
    assert created.available is True

    retrieved = adapter.get(created.project_id)
    assert retrieved == created

    listing = adapter.list()
    assert listing.project_count == 1
    assert listing.projects[0].project_id == created.project_id

    inspected = adapter.inspect(created.project_id)
    assert isinstance(inspected, ProjectInspectionContract)
    assert inspected.valid is True
    assert inspected.manifest is not None

    validated = adapter.validate(created.project_id)
    assert validated.valid is True

    updated = adapter.update(
        created.project_id,
        name="Updated Contract Project",
    )
    assert updated.name == "Updated Contract Project"

    opened = adapter.open(project_path)
    assert opened.project_id == created.project_id

    adapter.remove_registration(created.project_id)


def test_asset_contract_adapter_covers_import_search_and_verification(
    settings,
    tmp_path: Path,
) -> None:
    context = create_application_context(settings)
    project_adapter = ProjectContractAdapter(context.project_service)
    asset_adapter = AssetContractAdapter(context.asset_service)

    project = project_adapter.create(
        tmp_path / "asset-contract-project",
        name="Asset Contract Project",
    )

    source = tmp_path / "reference.txt"
    source.write_text("Contract adapter reference.", encoding="utf-8")

    imported = asset_adapter.import_file(
        project.project_id,
        source,
        name="Reference Document",
        tags=["reference", "contract"],
        metadata={"origin": "test"},
    )

    assert isinstance(imported, AssetContract)
    assert imported.project_id == project.project_id
    assert imported.available is True
    assert imported.tags == ("contract", "reference")

    retrieved = asset_adapter.get(imported.id)
    assert retrieved.id == imported.id

    listing = asset_adapter.list(
        project.project_id,
        tag="reference",
    )

    assert isinstance(listing, AssetListContract)
    assert listing.asset_count == 1
    assert listing.assets[0].id == imported.id

    verification = asset_adapter.verify(imported.id)
    assert isinstance(verification, AssetVerificationContract)
    assert verification.available is True
    assert verification.valid is True

    updated = asset_adapter.update_metadata(
        imported.id,
        description="Updated description.",
        tags=["updated"],
    )
    assert updated.description == "Updated description."
    assert updated.tags == ("updated",)

    asset_adapter.remove(imported.id)

    assert asset_adapter.list(project.project_id).asset_count == 0


class FakeProjectTransferService:
    """Controlled transfer service for adapter boundary tests."""

    def __init__(self, tmp_path: Path) -> None:
        self.archive_path = tmp_path / "exported-project.zip"
        self.project = ProjectMetadata(
            project_id="00000000-0000-0000-0000-000000000001",
            name="Imported Project",
            description="Transfer adapter test.",
            project_path=str(tmp_path / "imported-project"),
            created_at="2026-01-01T00:00:00+00:00",
            updated_at="2026-01-01T00:00:00+00:00",
            available=True,
        )

    def export_project(
        self,
        project_id: str,
        archive_path: str | Path,
    ) -> Path:
        return self.archive_path

    def import_project(
        self,
        archive_path: str | Path,
        destination: str | Path,
        *,
        storage_mode: str = "project",
    ) -> ProjectMetadata:
        return self.project


def test_project_transfer_contract_adapter_returns_typed_results(
    tmp_path: Path,
) -> None:
    adapter = ProjectTransferContractAdapter(FakeProjectTransferService(tmp_path))

    exported = adapter.export_project(
        "project-001",
        tmp_path / "requested-export.zip",
    )

    assert isinstance(exported, ProjectExportContract)
    assert exported.project_id == "project-001"
    assert exported.archive_path == tmp_path / "exported-project.zip"

    imported = adapter.import_project(
        tmp_path / "source.zip",
        tmp_path / "destination",
        storage_mode="external",
    )

    assert isinstance(imported, ProjectImportContract)
    assert imported.project.name == "Imported Project"
    assert imported.storage_mode == "external"


def test_persistence_contracts_serialize_to_json_compatible_data(
    settings,
) -> None:
    context = create_application_context(settings)
    adapter = TaskContractAdapter(context.task_service)

    task = adapter.create(
        "Serialize contract",
        payload={"source": "test"},
    )

    data = task.to_dict()
    serialized = task.to_json()

    assert data["payload"] == {"source": "test"}
    assert '"name":"Serialize contract"' in serialized
