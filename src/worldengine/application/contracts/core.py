"""Typed response contracts for core WCE application services."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from pydantic import Field

from worldengine.application.contracts.common import ContractModel


class WorkspaceInitializationContract(ContractModel):
    """Resolved storage locations after successful workspace initialization."""

    workspace_root: Path
    state_root: Path
    logs_root: Path
    temporary_root: Path
    data_root: Path
    external_storage: bool


class HardwareInspectionContract(ContractModel):
    """Portable hardware and storage inspection result."""

    operating_system: str
    operating_system_version: str
    architecture: str
    processor: str
    logical_cpu_count: int | None = None
    physical_memory_bytes: int | None = None
    workspace_free_bytes: int | None = None
    external_storage_free_bytes: int | None = None
    gpu_detection: str = "not_implemented"


class BlueprintDocumentContract(ContractModel):
    """Validated blueprint data with source and summary metadata."""

    source_path: Path
    blueprint_id: str
    name: str
    schema_version: str
    region_count: int = Field(ge=0)
    blueprint: dict[str, Any]


class PlanStepContract(ContractModel):
    """One step in a deterministic construction plan."""

    id: str
    title: str
    domain: str
    target_id: str
    description: str
    artifact_type: str
    dependencies: tuple[str, ...]
    input_fingerprint: str


class ConstructionPlanContract(ContractModel):
    """Stable application representation of a construction plan."""

    id: str
    blueprint_id: str
    blueprint_name: str
    blueprint_fingerprint: str
    schema_version: str
    steps: tuple[PlanStepContract, ...]
    project_id: str | None = None


class ChangeImpactContract(ContractModel):
    """Typed summary of work affected by a blueprint revision."""

    old_plan_id: str
    new_plan_id: str
    old_blueprint_fingerprint: str
    new_blueprint_fingerprint: str
    changed_paths: tuple[str, ...]
    affected_step_ids: tuple[str, ...]
    obsolete_step_ids: tuple[str, ...]
    requires_rebuild: bool


class PlanImportContract(ContractModel):
    """Summary of importing a construction plan into persistent task storage."""

    plan_id: str
    blueprint_id: str
    blueprint_fingerprint: str
    tasks_created: int = Field(ge=0)
    tasks_reused: int = Field(ge=0)
    task_count: int = Field(ge=0)
    task_ids: dict[str, str]


class ConstructionTaskContract(ContractModel):
    """Task information associated with a construction plan step.

    Detail fields are absent from summary-only task listings.
    """

    step_id: str
    task_id: str
    name: str
    description: str
    status: str
    payload: dict[str, Any] | None = None
    dependencies: list[str] | None = None
    latest_checkpoint: dict[str, Any] | None = None


class PlanTaskListContract(ContractModel):
    """Summary listing of tasks associated with a construction plan."""

    plan_id: str
    task_count: int = Field(ge=0)
    tasks: tuple[ConstructionTaskContract, ...]


class PlanInspectionContract(ContractModel):
    """Detailed construction plan inspection response."""

    plan_id: str
    plan: dict[str, Any]
    task_count: int = Field(ge=0)
    tasks: tuple[ConstructionTaskContract, ...]
    artifact_ids: dict[str, list[str]]
    reconciliations: tuple[dict[str, Any], ...]


class PlanReconciliationContract(ContractModel):
    """Typed summary of reconciling two construction plan versions."""

    old_plan_id: str
    new_plan_id: str
    blueprint_id: str
    blueprint_fingerprint: str
    tasks_created: int = Field(ge=0)
    tasks_reused: int = Field(ge=0)
    task_count: int = Field(ge=0)
    artifacts_reused: int = Field(ge=0)
    artifacts_marked_stale: int = Field(ge=0)
    affected_step_ids: tuple[str, ...]
    obsolete_step_ids: tuple[str, ...]
    task_ids: dict[str, str]
    artifact_ids: dict[str, tuple[str, ...]]


class BlueprintReconciliationContract(ContractModel):
    """Combined change-impact and persistent reconciliation result."""

    change_impact: ChangeImpactContract
    reconciliation: PlanReconciliationContract
