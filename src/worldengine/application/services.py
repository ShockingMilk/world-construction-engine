"""Application services coordinating World Construction Engine operations."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Any

from worldengine.artifacts import (
    ArtifactRecord,
    ArtifactStore,
    ArtifactValidationRecord,
)
from worldengine.blueprints import WorldBlueprint, load_blueprint
from worldengine.construction import (
    ConstructionManager,
    PlanImportResult,
    ReconciliationResult,
)
from worldengine.hardware import HardwareReport, inspect_hardware
from worldengine.planning import (
    ChangeImpactReport,
    ConstructionPlan,
    analyze_change_impact,
    plan_blueprint,
)
from worldengine.registry import (
    RegistryDocument,
    load_registry_directory,
)
from worldengine.storage import StorageLayout
from worldengine.tasks import (
    ConstructionCheckpoint,
    ConstructionTask,
    TaskStore,
)
from worldengine.validation import (
    ValidationContract,
    ValidationResult,
)


class WorkspaceService:
    """Initialize and inspect a WCE workspace."""

    def __init__(
        self,
        layout: StorageLayout,
        task_store_factory: Callable[[], TaskStore],
    ) -> None:
        self.layout = layout
        self._task_store_factory = task_store_factory

    def initialize(self) -> StorageLayout:
        """Create the configured workspace and initialize task persistence."""

        self.layout.ensure_layout()
        self._task_store_factory()
        return self.layout

    def inspect(self) -> HardwareReport:
        """Inspect hardware and configured storage."""

        return inspect_hardware(self.layout)


class BlueprintService:
    """Load and validate authoritative blueprint documents."""

    def load(self, path: str | Path) -> WorldBlueprint:
        return load_blueprint(path)

    def validate(self, path: str | Path) -> WorldBlueprint:
        """Load a blueprint, applying the domain model's validation."""

        return self.load(path)


class PlanningService:
    """Create deterministic plans and analyze blueprint changes."""

    def __init__(self, blueprints: BlueprintService) -> None:
        self.blueprints = blueprints

    def create_from_blueprint(
        self,
        blueprint: WorldBlueprint,
        *,
        project_id: str | None = None,
    ) -> ConstructionPlan:
        return plan_blueprint(
            blueprint,
            project_id=project_id,
        )

    def create_from_file(
        self,
        path: str | Path,
        *,
        project_id: str | None = None,
    ) -> ConstructionPlan:
        blueprint = self.blueprints.load(path)
        return self.create_from_blueprint(
            blueprint,
            project_id=project_id,
        )

    def analyze_blueprints(
        self,
        old_blueprint: WorldBlueprint,
        new_blueprint: WorldBlueprint,
        *,
        project_id: str | None = None,
    ) -> ChangeImpactReport:
        return analyze_change_impact(
            old_blueprint,
            new_blueprint,
            project_id=project_id,
        )

    def analyze_files(
        self,
        old_path: str | Path,
        new_path: str | Path,
        *,
        project_id: str | None = None,
    ) -> ChangeImpactReport:
        old_blueprint = self.blueprints.load(old_path)
        new_blueprint = self.blueprints.load(new_path)

        return self.analyze_blueprints(
            old_blueprint,
            new_blueprint,
            project_id=project_id,
        )


class TaskService:
    """Expose task and checkpoint operations to application clients."""

    def __init__(self, store: TaskStore) -> None:
        self.store = store

    def create(
        self,
        name: str,
        description: str = "",
        payload: dict[str, Any] | None = None,
        dependencies: list[str] | None = None,
    ) -> ConstructionTask:
        return self.store.create_task(
            name=name,
            description=description,
            payload=payload,
            dependencies=dependencies,
        )

    def get(self, task_id: str) -> ConstructionTask:
        return self.store.get_task(task_id)

    def list(
        self,
        status: str | None = None,
    ) -> list[ConstructionTask]:
        return self.store.list_tasks(status=status)

    def set_status(
        self,
        task_id: str,
        status: str,
    ) -> ConstructionTask:
        return self.store.set_status(task_id, status)

    def dependencies(self, task_id: str) -> list[str]:
        return self.store.dependencies(task_id)

    def save_checkpoint(
        self,
        task_id: str,
        name: str,
        payload: dict[str, Any],
    ) -> ConstructionCheckpoint:
        return self.store.save_checkpoint(
            task_id,
            name,
            payload,
        )

    def latest_checkpoint(
        self,
        task_id: str,
    ) -> ConstructionCheckpoint | None:
        return self.store.latest_checkpoint(task_id)


class RegistryService:
    """Load and validate configured third-party registries."""

    def __init__(self, directory: str | Path) -> None:
        self.directory = Path(directory)

    def load_all(self) -> dict[str, RegistryDocument]:
        return load_registry_directory(self.directory)


class ArtifactService:
    """Expose artifact registration, validation, and lifecycle operations."""

    def __init__(self, store: ArtifactStore) -> None:
        self.store = store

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
    ) -> ArtifactRecord:
        return self.store.register_artifact(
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

    def get(self, artifact_id: str) -> ArtifactRecord:
        return self.store.get_artifact(artifact_id)

    def list(
        self,
        *,
        status: str | None = None,
        plan_id: str | None = None,
        step_id: str | None = None,
    ) -> list[ArtifactRecord]:
        return self.store.list_artifacts(
            status=status,
            plan_id=plan_id,
            step_id=step_id,
        )

    def set_status(
        self,
        artifact_id: str,
        status: str,
    ) -> ArtifactRecord:
        return self.store.set_status(artifact_id, status)

    def mark_stale(self, artifact_id: str) -> ArtifactRecord:
        return self.store.mark_stale(artifact_id)

    def validate(
        self,
        artifact_id: str,
        payload: dict[str, Any],
        contract: ValidationContract,
    ) -> ValidationResult:
        return self.store.validate_artifact(
            artifact_id,
            payload,
            contract,
        )

    def validation_history(
        self,
        artifact_id: str,
    ) -> list[ArtifactValidationRecord]:
        return self.store.validation_history(artifact_id)


class ConstructionService:
    """Coordinate blueprint, planning, task, and artifact workflows."""

    def __init__(
        self,
        *,
        manager: ConstructionManager,
        blueprint_service: BlueprintService,
        planning_service: PlanningService,
        task_store: TaskStore,
    ) -> None:
        self.manager = manager
        self.blueprints = blueprint_service
        self.planning = planning_service
        self.task_store = task_store

    def import_blueprint(
        self,
        path: str | Path,
        *,
        project_id: str | None = None,
    ) -> PlanImportResult:
        blueprint = self.blueprints.load(path)
        plan = self.planning.create_from_blueprint(
            blueprint,
            project_id=project_id,
        )
        return self.manager.import_plan(plan)

    def import_plan(
        self,
        plan: ConstructionPlan,
    ) -> PlanImportResult:
        return self.manager.import_plan(plan)

    def list_plan_tasks(
        self,
        plan_id: str,
    ) -> dict[str, Any]:
        task_ids = self.manager.get_plan_task_ids(plan_id)
        tasks_by_id = {task.id: task for task in self.manager.get_plan_tasks(plan_id)}

        records = [
            self._task_record(
                tasks_by_id[task_id],
                step_id,
                include_details=False,
            )
            for step_id, task_id in sorted(task_ids.items())
        ]

        return {
            "plan_id": plan_id,
            "task_count": len(records),
            "tasks": records,
        }

    def inspect_plan(
        self,
        plan_id: str,
    ) -> dict[str, Any]:
        task_ids = self.manager.get_plan_task_ids(plan_id)
        tasks_by_id = {task.id: task for task in self.manager.get_plan_tasks(plan_id)}

        records = [
            self._task_record(
                tasks_by_id[task_id],
                step_id,
                include_details=True,
            )
            for step_id, task_id in sorted(task_ids.items())
        ]

        return {
            "plan": self.manager.get_plan_metadata(plan_id),
            "plan_id": plan_id,
            "task_count": len(records),
            "tasks": records,
            "artifact_ids": self.manager.get_plan_artifact_ids(plan_id),
            "reconciliations": self.manager.get_plan_reconciliations(plan_id),
        }

    def reconcile_blueprints(
        self,
        old_path: str | Path,
        new_path: str | Path,
        *,
        project_id: str | None = None,
    ) -> tuple[ChangeImpactReport, ReconciliationResult]:
        old_blueprint = self.blueprints.load(old_path)
        new_blueprint = self.blueprints.load(new_path)

        old_plan = self.planning.create_from_blueprint(
            old_blueprint,
            project_id=project_id,
        )
        new_plan = self.planning.create_from_blueprint(
            new_blueprint,
            project_id=project_id,
        )

        impact = self.planning.analyze_blueprints(
            old_blueprint,
            new_blueprint,
            project_id=project_id,
        )

        # Reconciliation requires the original plan to exist in persistent
        # construction storage. Import is idempotent for an existing plan.
        self.manager.import_plan(old_plan)

        result = self.manager.reconcile_plans(
            old_plan,
            new_plan,
        )

        return impact, result

    def reconcile_plans(
        self,
        old_plan: ConstructionPlan,
        new_plan: ConstructionPlan,
    ) -> ReconciliationResult:
        return self.manager.reconcile_plans(
            old_plan,
            new_plan,
        )

    def get_plan_metadata(self, plan_id: str) -> dict[str, Any]:
        return self.manager.get_plan_metadata(plan_id)

    def get_plan_task_ids(self, plan_id: str) -> dict[str, str]:
        return self.manager.get_plan_task_ids(plan_id)

    def get_plan_artifact_ids(
        self,
        plan_id: str,
    ) -> dict[str, list[str]]:
        return self.manager.get_plan_artifact_ids(plan_id)

    def _task_record(
        self,
        task: ConstructionTask,
        step_id: str,
        *,
        include_details: bool,
    ) -> dict[str, Any]:
        record: dict[str, Any] = {
            "step_id": step_id,
            "task_id": task.id,
            "name": task.name,
            "description": task.description,
            "status": task.status,
        }

        if include_details:
            checkpoint = self.task_store.latest_checkpoint(task.id)

            record.update(
                {
                    "payload": task.payload,
                    "dependencies": self.task_store.dependencies(task.id),
                    "latest_checkpoint": (None if checkpoint is None else checkpoint.__dict__),
                }
            )

        return record
