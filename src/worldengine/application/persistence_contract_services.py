"""Typed adapters for persistence-backed application services."""

from __future__ import annotations

from dataclasses import asdict
from pathlib import Path
from typing import Any

from worldengine.application.contracts.persistence import (
    ArtifactContract,
    ArtifactListContract,
    ArtifactValidationContract,
    ArtifactValidationRecordContract,
    AssetContract,
    AssetListContract,
    AssetVerificationContract,
    CheckpointContract,
    ProjectExportContract,
    ProjectImportContract,
    ProjectInspectionContract,
    ProjectListContract,
    ProjectMetadataContract,
    TaskContract,
    TaskDependenciesContract,
    TaskListContract,
)
from worldengine.application.project_services import AssetService, ProjectService
from worldengine.application.project_transfer import ProjectTransferService
from worldengine.application.services import ArtifactService, TaskService
from worldengine.validation import ValidationResult


def _task_contract(task: Any) -> TaskContract:
    return TaskContract.model_validate(asdict(task))


def _checkpoint_contract(checkpoint: Any) -> CheckpointContract:
    return CheckpointContract.model_validate(asdict(checkpoint))


def _artifact_contract(artifact: Any) -> ArtifactContract:
    return ArtifactContract.model_validate(asdict(artifact))


def _validation_contract(result: ValidationResult) -> ArtifactValidationContract:
    return ArtifactValidationContract.model_validate(asdict(result))


def _validation_record_contract(record: Any) -> ArtifactValidationRecordContract:
    return ArtifactValidationRecordContract.model_validate(asdict(record))


def _project_contract(project: Any) -> ProjectMetadataContract:
    return ProjectMetadataContract.model_validate(project.model_dump(mode="python"))


def _asset_contract(asset: Any) -> AssetContract:
    data = asset.model_dump(mode="python")
    data["tags"] = tuple(data["tags"])
    return AssetContract.model_validate(data)


class TaskContractAdapter:
    """Expose typed task and checkpoint operations."""

    def __init__(self, service: TaskService) -> None:
        self.service = service

    def create(
        self,
        name: str,
        description: str = "",
        payload: dict[str, Any] | None = None,
        dependencies: list[str] | None = None,
    ) -> TaskContract:
        task = self.service.create(
            name=name,
            description=description,
            payload=payload,
            dependencies=dependencies,
        )
        return _task_contract(task)

    def get(self, task_id: str) -> TaskContract:
        return _task_contract(self.service.get(task_id))

    def list(self, status: str | None = None) -> TaskListContract:
        tasks = tuple(_task_contract(task) for task in self.service.list(status=status))
        return TaskListContract(
            task_count=len(tasks),
            tasks=tasks,
        )

    def set_status(self, task_id: str, status: str) -> TaskContract:
        return _task_contract(self.service.set_status(task_id, status))

    def dependencies(self, task_id: str) -> TaskDependenciesContract:
        return TaskDependenciesContract(
            task_id=task_id,
            dependencies=tuple(self.service.dependencies(task_id)),
        )

    def save_checkpoint(
        self,
        task_id: str,
        name: str,
        payload: dict[str, Any],
    ) -> CheckpointContract:
        checkpoint = self.service.save_checkpoint(
            task_id,
            name,
            payload,
        )
        return _checkpoint_contract(checkpoint)

    def latest_checkpoint(self, task_id: str) -> CheckpointContract | None:
        checkpoint = self.service.latest_checkpoint(task_id)

        if checkpoint is None:
            return None

        return _checkpoint_contract(checkpoint)


class ArtifactContractAdapter:
    """Expose typed artifact registration, lifecycle, and validation results."""

    def __init__(self, service: ArtifactService) -> None:
        self.service = service

    def register(
        self,
        *,
        plan_id: str,
        step_id: str,
        artifact_type: str,
        relative_path: str,
        source_fingerprint: str,
        provenance: dict[str, Any],
        sha256_digest: str | None = None,
        media_type: str | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> ArtifactContract:
        artifact = self.service.register(
            plan_id=plan_id,
            step_id=step_id,
            artifact_type=artifact_type,
            relative_path=relative_path,
            source_fingerprint=source_fingerprint,
            provenance=provenance,
            sha256_digest=sha256_digest,
            media_type=media_type,
            metadata=metadata,
        )
        return _artifact_contract(artifact)

    def get(self, artifact_id: str) -> ArtifactContract:
        return _artifact_contract(self.service.get(artifact_id))

    def list(
        self,
        *,
        status: str | None = None,
        plan_id: str | None = None,
        step_id: str | None = None,
    ) -> ArtifactListContract:
        artifacts = tuple(
            _artifact_contract(artifact)
            for artifact in self.service.list(
                status=status,
                plan_id=plan_id,
                step_id=step_id,
            )
        )
        return ArtifactListContract(
            artifact_count=len(artifacts),
            artifacts=artifacts,
        )

    def set_status(self, artifact_id: str, status: str) -> ArtifactContract:
        return _artifact_contract(self.service.set_status(artifact_id, status))

    def mark_stale(self, artifact_id: str) -> ArtifactContract:
        return _artifact_contract(self.service.mark_stale(artifact_id))

    def validate(
        self,
        artifact_id: str,
        payload: dict[str, Any],
        contract: Any,
    ) -> ArtifactValidationContract:
        result = self.service.validate(
            artifact_id,
            payload,
            contract,
        )
        return _validation_contract(result)

    def validation_history(
        self,
        artifact_id: str,
    ) -> tuple[ArtifactValidationRecordContract, ...]:
        return tuple(
            _validation_record_contract(record)
            for record in self.service.validation_history(artifact_id)
        )


class ProjectContractAdapter:
    """Expose typed project creation, registration, and inspection results."""

    def __init__(self, service: ProjectService) -> None:
        self.service = service

    def create(
        self,
        project_path: str | Path,
        *,
        name: str,
        description: str = "",
        storage_mode: str = "project",
    ) -> ProjectMetadataContract:
        return _project_contract(
            self.service.create(
                project_path,
                name=name,
                description=description,
                storage_mode=storage_mode,
            )
        )

    def open(self, project_path: str | Path) -> ProjectMetadataContract:
        return _project_contract(self.service.open(project_path))

    def get(self, project_id: str) -> ProjectMetadataContract:
        return _project_contract(self.service.get(project_id))

    def list(self) -> ProjectListContract:
        projects = tuple(_project_contract(project) for project in self.service.list())
        return ProjectListContract(
            project_count=len(projects),
            projects=projects,
        )

    def inspect(self, project_id: str) -> ProjectInspectionContract:
        result = self.service.inspect(project_id)
        manifest = result.get("manifest")

        return ProjectInspectionContract(
            project=_project_contract(result["project"]),
            valid=result["valid"],
            errors=tuple(result["errors"]),
            blueprint_directory=result.get("blueprint_directory"),
            asset_directory=result.get("asset_directory"),
            manifest=(None if manifest is None else manifest.model_dump(mode="json")),
        )

    def update(
        self,
        project_id: str,
        *,
        name: str | None = None,
        description: str | None = None,
        storage_mode: str | None = None,
    ) -> ProjectMetadataContract:
        return _project_contract(
            self.service.update(
                project_id,
                name=name,
                description=description,
                storage_mode=storage_mode,
            )
        )

    def validate(self, project_id: str) -> ProjectInspectionContract:
        result = self.service.validate(project_id)
        manifest = result.get("manifest")

        return ProjectInspectionContract(
            project=_project_contract(result["project"]),
            valid=result["valid"],
            errors=tuple(result["errors"]),
            blueprint_directory=result.get("blueprint_directory"),
            asset_directory=result.get("asset_directory"),
            manifest=(None if manifest is None else manifest.model_dump(mode="json")),
        )

    def remove_registration(self, project_id: str) -> None:
        self.service.remove_registration(project_id)


class AssetContractAdapter:
    """Expose typed project asset management and integrity results."""

    def __init__(self, service: AssetService) -> None:
        self.service = service

    def import_file(
        self,
        project_id: str,
        source_path: str | Path,
        *,
        name: str | None = None,
        description: str = "",
        category: str = "imported",
        tags: list[str] | None = None,
        metadata: dict[str, Any] | None = None,
        artifact_id: str | None = None,
    ) -> AssetContract:
        asset = self.service.import_file(
            project_id,
            source_path,
            name=name,
            description=description,
            category=category,
            tags=tags,
            metadata=metadata,
            artifact_id=artifact_id,
        )
        return _asset_contract(asset)

    def get(self, asset_id: str) -> AssetContract:
        return _asset_contract(self.service.get(asset_id))

    def list(
        self,
        project_id: str,
        *,
        category: str | None = None,
        tag: str | None = None,
        query: str | None = None,
    ) -> AssetListContract:
        assets = tuple(
            _asset_contract(asset)
            for asset in self.service.list(
                project_id,
                category=category,
                tag=tag,
                query=query,
            )
        )
        return AssetListContract(
            project_id=project_id,
            asset_count=len(assets),
            assets=assets,
        )

    def update_metadata(
        self,
        asset_id: str,
        *,
        name: str | None = None,
        description: str | None = None,
        category: str | None = None,
        tags: list[str] | None = None,
        metadata: dict[str, Any] | None = None,
        artifact_id: str | None = None,
    ) -> AssetContract:
        asset = self.service.update_metadata(
            asset_id,
            name=name,
            description=description,
            category=category,
            tags=tags,
            metadata=metadata,
            artifact_id=artifact_id,
        )
        return _asset_contract(asset)

    def link_artifact(
        self,
        asset_id: str,
        artifact_id: str,
    ) -> AssetContract:
        return _asset_contract(self.service.link_artifact(asset_id, artifact_id))

    def verify(self, asset_id: str) -> AssetVerificationContract:
        return AssetVerificationContract.model_validate(self.service.verify(asset_id))

    def remove(
        self,
        asset_id: str,
        *,
        delete_file: bool = False,
    ) -> None:
        self.service.remove(asset_id, delete_file=delete_file)


class ProjectTransferContractAdapter:
    """Expose typed project archive import and export results."""

    def __init__(self, service: ProjectTransferService) -> None:
        self.service = service

    def export_project(
        self,
        project_id: str,
        archive_path: str | Path,
    ) -> ProjectExportContract:
        result = self.service.export_project(project_id, archive_path)
        return ProjectExportContract(
            project_id=project_id,
            archive_path=result,
        )

    def import_project(
        self,
        archive_path: str | Path,
        destination: str | Path,
        *,
        storage_mode: str = "project",
    ) -> ProjectImportContract:
        project = self.service.import_project(
            archive_path,
            destination,
            storage_mode=storage_mode,
        )
        return ProjectImportContract(
            project=_project_contract(project),
            storage_mode=storage_mode,
        )
