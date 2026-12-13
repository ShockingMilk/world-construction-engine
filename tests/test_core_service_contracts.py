"""Tests for typed core application service contracts."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from worldengine.application.contract_services import (
    BlueprintContractAdapter,
    ConstructionContractAdapter,
    PlanningContractAdapter,
    WorkspaceContractAdapter,
)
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
from worldengine.blueprints import WorldBlueprint
from worldengine.construction import PlanImportResult, ReconciliationResult
from worldengine.hardware import HardwareReport
from worldengine.planning import (
    ChangeImpactReport,
    ConstructionPlan,
    PlanStep,
)
from worldengine.storage import StorageLayout


def make_blueprint(name: str = "Example World") -> WorldBlueprint:
    return WorldBlueprint(
        id="example-world",
        name=name,
        regions=[
            {
                "id": "north",
                "name": "Northern Reach",
                "biome": "temperate",
            }
        ],
    )


def make_plan() -> ConstructionPlan:
    step = PlanStep(
        id="world:example-world:foundation",
        title="Prepare Example World",
        domain="world",
        target_id="example-world",
        description="Prepare the world foundation.",
        artifact_type="world-foundation-specification",
        dependencies=(),
        input_fingerprint="a" * 64,
    )

    return ConstructionPlan(
        id="example-world-plan",
        blueprint_id="example-world",
        blueprint_name="Example World",
        blueprint_fingerprint="b" * 64,
        schema_version="1.0",
        steps=(step,),
    )


def make_impact() -> ChangeImpactReport:
    return ChangeImpactReport(
        old_plan_id="old-plan",
        new_plan_id="new-plan",
        old_blueprint_fingerprint="a" * 64,
        new_blueprint_fingerprint="b" * 64,
        changed_paths=("/regions/north/biome",),
        affected_step_ids=("region:example-world:north:terrain",),
        obsolete_step_ids=(),
    )


def make_import_result() -> PlanImportResult:
    return PlanImportResult(
        plan_id="example-world-plan",
        blueprint_id="example-world",
        blueprint_fingerprint="b" * 64,
        tasks_created=1,
        tasks_reused=0,
        task_ids={"foundation": "task-1"},
    )


def make_reconciliation_result() -> ReconciliationResult:
    return ReconciliationResult(
        old_plan_id="old-plan",
        new_plan_id="new-plan",
        blueprint_id="example-world",
        blueprint_fingerprint="b" * 64,
        tasks_created=1,
        tasks_reused=2,
        artifacts_reused=1,
        artifacts_marked_stale=0,
        affected_step_ids=("foundation",),
        obsolete_step_ids=(),
        task_ids={"foundation": "task-1"},
        artifact_ids={"foundation": ("artifact-1",)},
    )


class FakeWorkspaceService:
    def __init__(self, layout: StorageLayout) -> None:
        self.layout = layout

    def initialize(self) -> StorageLayout:
        return self.layout

    def inspect(self) -> HardwareReport:
        return HardwareReport(
            operating_system="TestOS",
            operating_system_version="1",
            architecture="test-architecture",
            processor="Test CPU",
            logical_cpu_count=8,
            physical_memory_bytes=16_000_000_000,
            workspace_free_bytes=10_000_000,
            external_storage_free_bytes=None,
        )


class FakeBlueprintService:
    def __init__(self, blueprint: WorldBlueprint) -> None:
        self.blueprint = blueprint

    def load(self, path: str | Path) -> WorldBlueprint:
        return self.blueprint

    def validate(self, path: str | Path) -> WorldBlueprint:
        return self.blueprint


class FakePlanningService:
    def __init__(self) -> None:
        self.plan = make_plan()
        self.impact = make_impact()

    def create_from_blueprint(
        self,
        blueprint: WorldBlueprint,
        *,
        project_id: str | None = None,
    ) -> ConstructionPlan:
        return self.plan

    def create_from_file(
        self,
        path: str | Path,
        *,
        project_id: str | None = None,
    ) -> ConstructionPlan:
        return self.plan

    def analyze_blueprints(
        self,
        old_blueprint: WorldBlueprint,
        new_blueprint: WorldBlueprint,
        *,
        project_id: str | None = None,
    ) -> ChangeImpactReport:
        return self.impact

    def analyze_files(
        self,
        old_path: str | Path,
        new_path: str | Path,
        *,
        project_id: str | None = None,
    ) -> ChangeImpactReport:
        return self.impact


class FakeConstructionService:
    def __init__(self) -> None:
        self.import_result = make_import_result()
        self.reconciliation_result = make_reconciliation_result()

    def import_blueprint(
        self,
        path: str | Path,
        *,
        project_id: str | None = None,
    ) -> PlanImportResult:
        return self.import_result

    def import_plan(self, plan: ConstructionPlan) -> PlanImportResult:
        return self.import_result

    def list_plan_tasks(self, plan_id: str) -> dict[str, Any]:
        return {
            "plan_id": plan_id,
            "task_count": 1,
            "tasks": [
                {
                    "step_id": "foundation",
                    "task_id": "task-1",
                    "name": "Prepare world",
                    "description": "Prepare the foundation.",
                    "status": "pending",
                }
            ],
        }

    def inspect_plan(self, plan_id: str) -> dict[str, Any]:
        return {
            "plan": {
                "plan_id": plan_id,
                "blueprint_id": "example-world",
            },
            "plan_id": plan_id,
            "task_count": 1,
            "tasks": [
                {
                    "step_id": "foundation",
                    "task_id": "task-1",
                    "name": "Prepare world",
                    "description": "Prepare the foundation.",
                    "status": "pending",
                    "payload": {"source": "test"},
                    "dependencies": [],
                    "latest_checkpoint": None,
                }
            ],
            "artifact_ids": {"foundation": ["artifact-1"]},
            "reconciliations": [],
        }

    def reconcile_blueprints(
        self,
        old_path: str | Path,
        new_path: str | Path,
        *,
        project_id: str | None = None,
    ) -> tuple[ChangeImpactReport, ReconciliationResult]:
        return make_impact(), self.reconciliation_result

    def reconcile_plans(
        self,
        old_plan: ConstructionPlan,
        new_plan: ConstructionPlan,
    ) -> ReconciliationResult:
        return self.reconciliation_result


def test_workspace_contract_adapter_returns_typed_results(tmp_path: Path) -> None:
    layout = StorageLayout(
        workspace_root=tmp_path / "workspace",
        state_root=tmp_path / "workspace" / "state",
        logs_root=tmp_path / "workspace" / "logs",
        temporary_root=tmp_path / "workspace" / "temporary",
        data_root=tmp_path / "workspace" / "data",
    )
    adapter = WorkspaceContractAdapter(FakeWorkspaceService(layout))

    initialized = adapter.initialize()
    inspected = adapter.inspect()

    assert isinstance(initialized, WorkspaceInitializationContract)
    assert initialized.workspace_root == layout.workspace_root
    assert initialized.data_root == layout.data_root
    assert initialized.external_storage is False

    assert isinstance(inspected, HardwareInspectionContract)
    assert inspected.operating_system == "TestOS"
    assert inspected.logical_cpu_count == 8


def test_blueprint_contract_adapter_returns_validated_document(
    tmp_path: Path,
) -> None:
    path = tmp_path / "blueprint.yaml"
    adapter = BlueprintContractAdapter(FakeBlueprintService(make_blueprint()))

    loaded = adapter.load(path)
    validated = adapter.validate(path)

    assert isinstance(loaded, BlueprintDocumentContract)
    assert loaded.source_path == path.resolve()
    assert loaded.blueprint_id == "example-world"
    assert loaded.name == "Example World"
    assert loaded.region_count == 1
    assert loaded.blueprint["regions"][0]["id"] == "north"

    assert validated == loaded


def test_planning_contract_adapter_returns_typed_plan_and_impact() -> None:
    adapter = PlanningContractAdapter(FakePlanningService())
    blueprint = make_blueprint()

    plan = adapter.create_from_blueprint(blueprint)
    file_plan = adapter.create_from_file("blueprint.yaml")
    impact = adapter.analyze_blueprints(blueprint, blueprint)
    file_impact = adapter.analyze_files("old.yaml", "new.yaml")

    assert isinstance(plan, ConstructionPlanContract)
    assert plan.id == "example-world-plan"
    assert len(plan.steps) == 1
    assert plan.steps[0].artifact_type == "world-foundation-specification"

    assert file_plan == plan

    assert isinstance(impact, ChangeImpactContract)
    assert impact.changed_paths == ("/regions/north/biome",)
    assert impact.requires_rebuild is True
    assert file_impact == impact


def test_construction_contract_adapter_returns_typed_import() -> None:
    adapter = ConstructionContractAdapter(FakeConstructionService())

    imported = adapter.import_plan(make_plan())
    imported_from_blueprint = adapter.import_blueprint("blueprint.yaml")

    assert isinstance(imported, PlanImportContract)
    assert imported.plan_id == "example-world-plan"
    assert imported.task_count == 1
    assert imported.task_ids == {"foundation": "task-1"}

    assert imported_from_blueprint == imported


def test_construction_contract_adapter_returns_typed_task_list() -> None:
    adapter = ConstructionContractAdapter(FakeConstructionService())

    result = adapter.list_plan_tasks("example-world-plan")

    assert isinstance(result, PlanTaskListContract)
    assert result.task_count == 1
    assert result.tasks[0].task_id == "task-1"
    assert result.tasks[0].payload is None


def test_construction_contract_adapter_returns_typed_inspection() -> None:
    adapter = ConstructionContractAdapter(FakeConstructionService())

    result = adapter.inspect_plan("example-world-plan")

    assert isinstance(result, PlanInspectionContract)
    assert result.plan_id == "example-world-plan"
    assert result.tasks[0].payload == {"source": "test"}
    assert result.tasks[0].dependencies == []
    assert result.artifact_ids == {"foundation": ["artifact-1"]}


def test_construction_contract_adapter_returns_reconciliation_contracts() -> None:
    adapter = ConstructionContractAdapter(FakeConstructionService())

    combined = adapter.reconcile_blueprints("old.yaml", "new.yaml")
    reconciled = adapter.reconcile_plans(make_plan(), make_plan())

    assert isinstance(combined, BlueprintReconciliationContract)
    assert combined.change_impact.requires_rebuild is True
    assert combined.reconciliation.tasks_created == 1
    assert combined.reconciliation.artifacts_reused == 1

    assert isinstance(reconciled, PlanReconciliationContract)
    assert reconciled.task_count == 1
    assert reconciled.task_ids == {"foundation": "task-1"}
    assert reconciled.artifact_ids == {"foundation": ("artifact-1",)}


def test_core_contracts_serialize_to_json_compatible_data() -> None:
    adapter = PlanningContractAdapter(FakePlanningService())
    result = adapter.create_from_blueprint(make_blueprint())

    data = result.to_dict()
    serialized = result.to_json()

    assert data["id"] == "example-world-plan"
    assert data["steps"][0]["dependencies"] == []
    assert '"blueprint_id":"example-world"' in serialized
