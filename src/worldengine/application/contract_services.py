"""Typed contract adapters for core application services."""

from __future__ import annotations

from pathlib import Path

from worldengine.application.contracts.core import (
    BlueprintDocumentContract,
    BlueprintReconciliationContract,
    ChangeImpactContract,
    ConstructionPlanContract,
    HardwareInspectionContract,
    PlanImportContract,
    PlanInspectionContract,
    PlanReconciliationContract,
    PlanTaskListContract,
    WorkspaceInitializationContract,
)
from worldengine.application.services import (
    BlueprintService,
    ConstructionService,
    PlanningService,
    WorkspaceService,
)
from worldengine.blueprints import WorldBlueprint
from worldengine.planning import (
    ChangeImpactReport,
    ConstructionPlan,
)


class WorkspaceContractAdapter:
    """Expose typed workspace initialization and inspection results."""

    def __init__(self, service: WorkspaceService) -> None:
        self.service = service

    def initialize(self) -> WorkspaceInitializationContract:
        """Initialize the workspace and return its resolved storage layout."""

        layout = self.service.initialize()

        return WorkspaceInitializationContract(
            workspace_root=layout.workspace_root,
            state_root=layout.state_root,
            logs_root=layout.logs_root,
            temporary_root=layout.temporary_root,
            data_root=layout.data_root,
            external_storage=layout.external_storage,
        )

    def inspect(self) -> HardwareInspectionContract:
        """Inspect hardware and storage using the existing domain service."""

        report = self.service.inspect()
        return HardwareInspectionContract.model_validate(report.to_dict())


class BlueprintContractAdapter:
    """Expose validated blueprint documents as typed application results."""

    def __init__(self, service: BlueprintService) -> None:
        self.service = service

    @staticmethod
    def _contract(
        path: str | Path,
        blueprint: WorldBlueprint,
    ) -> BlueprintDocumentContract:
        """Convert an authoritative domain blueprint to its response contract."""

        return BlueprintDocumentContract(
            source_path=Path(path).expanduser().resolve(),
            blueprint_id=blueprint.id,
            name=blueprint.name,
            schema_version=blueprint.schema_version,
            region_count=len(blueprint.regions),
            blueprint=blueprint.model_dump(mode="json"),
        )

    def load(self, path: str | Path) -> BlueprintDocumentContract:
        """Load a blueprint and return its typed representation."""

        blueprint = self.service.load(path)
        return self._contract(path, blueprint)

    def validate(self, path: str | Path) -> BlueprintDocumentContract:
        """Validate a blueprint and return its typed representation."""

        blueprint = self.service.validate(path)
        return self._contract(path, blueprint)


class PlanningContractAdapter:
    """Expose typed construction plans and blueprint change-impact reports."""

    def __init__(self, service: PlanningService) -> None:
        self.service = service

    @staticmethod
    def _plan_contract(plan: ConstructionPlan) -> ConstructionPlanContract:
        return ConstructionPlanContract.model_validate(plan.to_dict())

    @staticmethod
    def _impact_contract(report: ChangeImpactReport) -> ChangeImpactContract:
        return ChangeImpactContract.model_validate(report.to_dict())

    def create_from_blueprint(
        self,
        blueprint: WorldBlueprint,
        *,
        project_id: str | None = None,
    ) -> ConstructionPlanContract:
        plan = self.service.create_from_blueprint(
            blueprint,
            project_id=project_id,
        )
        return self._plan_contract(plan)

    def create_from_file(
        self,
        path: str | Path,
        *,
        project_id: str | None = None,
    ) -> ConstructionPlanContract:
        plan = self.service.create_from_file(
            path,
            project_id=project_id,
        )
        return self._plan_contract(plan)

    def analyze_blueprints(
        self,
        old_blueprint: WorldBlueprint,
        new_blueprint: WorldBlueprint,
        *,
        project_id: str | None = None,
    ) -> ChangeImpactContract:
        report = self.service.analyze_blueprints(
            old_blueprint,
            new_blueprint,
            project_id=project_id,
        )
        return self._impact_contract(report)

    def analyze_files(
        self,
        old_path: str | Path,
        new_path: str | Path,
        *,
        project_id: str | None = None,
    ) -> ChangeImpactContract:
        report = self.service.analyze_files(
            old_path,
            new_path,
            project_id=project_id,
        )
        return self._impact_contract(report)


class ConstructionContractAdapter:
    """Expose typed plan import, inspection, and reconciliation responses."""

    def __init__(self, service: ConstructionService) -> None:
        self.service = service

    def import_blueprint(
        self,
        path: str | Path,
        *,
        project_id: str | None = None,
    ) -> PlanImportContract:
        result = self.service.import_blueprint(
            path,
            project_id=project_id,
        )
        return PlanImportContract(
            plan_id=result.plan_id,
            blueprint_id=result.blueprint_id,
            blueprint_fingerprint=result.blueprint_fingerprint,
            tasks_created=result.tasks_created,
            tasks_reused=result.tasks_reused,
            task_count=result.task_count,
            task_ids=result.task_ids,
        )

    def import_plan(self, plan: ConstructionPlan) -> PlanImportContract:
        result = self.service.import_plan(plan)
        return PlanImportContract(
            plan_id=result.plan_id,
            blueprint_id=result.blueprint_id,
            blueprint_fingerprint=result.blueprint_fingerprint,
            tasks_created=result.tasks_created,
            tasks_reused=result.tasks_reused,
            task_count=result.task_count,
            task_ids=result.task_ids,
        )

    def list_plan_tasks(self, plan_id: str) -> PlanTaskListContract:
        result = self.service.list_plan_tasks(plan_id)
        return PlanTaskListContract.model_validate(result)

    def inspect_plan(self, plan_id: str) -> PlanInspectionContract:
        result = self.service.inspect_plan(plan_id)

        return PlanInspectionContract(
            plan_id=result["plan_id"],
            plan=result["plan"],
            task_count=result["task_count"],
            tasks=tuple(result["tasks"]),
            artifact_ids=result["artifact_ids"],
            reconciliations=tuple(result["reconciliations"]),
        )

    def reconcile_blueprints(
        self,
        old_path: str | Path,
        new_path: str | Path,
        *,
        project_id: str | None = None,
    ) -> BlueprintReconciliationContract:
        impact, result = self.service.reconcile_blueprints(
            old_path,
            new_path,
            project_id=project_id,
        )

        return BlueprintReconciliationContract(
            change_impact=ChangeImpactContract.model_validate(impact.to_dict()),
            reconciliation=PlanReconciliationContract.model_validate(result.to_dict()),
        )

    def reconcile_plans(
        self,
        old_plan: ConstructionPlan,
        new_plan: ConstructionPlan,
    ) -> PlanReconciliationContract:
        result = self.service.reconcile_plans(old_plan, new_plan)
        return PlanReconciliationContract.model_validate(result.to_dict())
