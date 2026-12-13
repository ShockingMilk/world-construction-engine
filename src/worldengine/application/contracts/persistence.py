"""Typed contracts for persistence-backed WCE application services."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from pydantic import Field

from worldengine.application.contracts.common import ContractModel


class TaskContract(ContractModel):
    """Persistent construction task."""

    id: str
    name: str
    description: str
    status: str
    payload: dict[str, Any]
    created_at: str
    updated_at: str


class CheckpointContract(ContractModel):
    """Persistent construction task checkpoint."""

    id: int
    task_id: str
    name: str
    payload: dict[str, Any]
    created_at: str


class TaskListContract(ContractModel):
    """Filtered task listing."""

    task_count: int = Field(ge=0)
    tasks: tuple[TaskContract, ...]


class TaskDependenciesContract(ContractModel):
    """Dependencies associated with a construction task."""

    task_id: str
    dependencies: tuple[str, ...]


class ArtifactContract(ContractModel):
    """Persistent artifact metadata and provenance."""

    id: str
    plan_id: str
    step_id: str
    artifact_type: str
    relative_path: str
    sha256: str | None = None
    media_type: str | None = None
    status: str
    source_fingerprint: str
    provenance: dict[str, Any]
    metadata: dict[str, Any]
    created_at: str
    updated_at: str


class ValidationIssueContract(ContractModel):
    """One artifact validation issue."""

    path: str
    message: str
    expected: str | None = None
    actual: str | None = None


class ArtifactValidationContract(ContractModel):
    """Result of validating an artifact payload."""

    contract_id: str
    artifact_type: str
    passed: bool
    checked_at: str
    issues: tuple[ValidationIssueContract, ...]


class ArtifactValidationRecordContract(ContractModel):
    """Persisted artifact validation attempt."""

    id: int
    artifact_id: str
    contract_id: str
    passed: bool
    issues: tuple[ValidationIssueContract, ...]
    checked_at: str


class ArtifactListContract(ContractModel):
    """Filtered artifact listing."""

    artifact_count: int = Field(ge=0)
    artifacts: tuple[ArtifactContract, ...]


class ProjectMetadataContract(ContractModel):
    """Project registration metadata."""

    project_id: str
    name: str
    description: str
    project_path: str
    created_at: str
    updated_at: str
    available: bool


class ProjectListContract(ContractModel):
    """Registered project listing."""

    project_count: int = Field(ge=0)
    projects: tuple[ProjectMetadataContract, ...]


class ProjectInspectionContract(ContractModel):
    """Project metadata and filesystem validation result."""

    project: ProjectMetadataContract
    valid: bool
    errors: tuple[str, ...]
    blueprint_directory: str | None = None
    asset_directory: str | None = None
    manifest: dict[str, Any] | None = None


class AssetContract(ContractModel):
    """User-facing project asset metadata."""

    id: str
    project_id: str
    name: str
    description: str
    category: str
    storage_mode: str
    relative_path: str
    media_type: str | None = None
    size_bytes: int = Field(ge=0)
    sha256: str
    tags: tuple[str, ...]
    metadata: dict[str, Any]
    artifact_id: str | None = None
    created_at: str
    updated_at: str
    available: bool


class AssetListContract(ContractModel):
    """Project-scoped asset listing."""

    project_id: str
    asset_count: int = Field(ge=0)
    assets: tuple[AssetContract, ...]


class AssetVerificationContract(ContractModel):
    """Asset availability and integrity verification result."""

    asset_id: str
    available: bool
    valid: bool
    error: str | None = None
    expected_sha256: str | None = None
    actual_sha256: str | None = None
    expected_size: int | None = None
    actual_size: int | None = None


class ProjectExportContract(ContractModel):
    """Successful project archive export."""

    project_id: str
    archive_path: Path


class ProjectImportContract(ContractModel):
    """Successful project archive import."""

    project: ProjectMetadataContract
    storage_mode: str
