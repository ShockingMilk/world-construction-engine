"""Cross-cutting verification for the WCE application contract layer."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from pydantic import BaseModel, ValidationError

import worldengine.application.contracts as contracts
from worldengine.application import ContractModel, RegistryService
from worldengine.application.contract_services import (
    BlueprintContractAdapter,
    ConstructionContractAdapter,
    PlanningContractAdapter,
    WorkspaceContractAdapter,
)
from worldengine.application.contracts.core import (
    ConstructionPlanContract,
    PlanStepContract,
)
from worldengine.application.contracts.persistence import TaskContract
from worldengine.application.persistence_contract_services import (
    ArtifactContractAdapter,
    AssetContractAdapter,
    ProjectContractAdapter,
    ProjectTransferContractAdapter,
    TaskContractAdapter,
)
from worldengine.registry import RegistryDocument


class ExplodingService:
    """Service double that raises one known exception for every operation."""

    def __init__(self, error: Exception) -> None:
        self.error = error

    def __getattr__(self, name: str):
        raise self.error


@pytest.mark.parametrize(
    "invoke",
    [
        pytest.param(
            lambda service: WorkspaceContractAdapter(service).initialize(),
            id="workspace",
        ),
        pytest.param(
            lambda service: BlueprintContractAdapter(service).load("blueprint.yaml"),
            id="blueprint",
        ),
        pytest.param(
            lambda service: PlanningContractAdapter(service).create_from_blueprint(None),
            id="planning",
        ),
        pytest.param(
            lambda service: ConstructionContractAdapter(service).import_plan(None),
            id="construction",
        ),
        pytest.param(
            lambda service: TaskContractAdapter(service).get("task-1"),
            id="task",
        ),
        pytest.param(
            lambda service: ArtifactContractAdapter(service).get("artifact-1"),
            id="artifact",
        ),
        pytest.param(
            lambda service: ProjectContractAdapter(service).get("project-1"),
            id="project",
        ),
        pytest.param(
            lambda service: AssetContractAdapter(service).get("asset-1"),
            id="asset",
        ),
        pytest.param(
            lambda service: ProjectTransferContractAdapter(service).export_project(
                "project-1",
                "export.zip",
            ),
            id="project-transfer",
        ),
    ],
)
def test_contract_adapters_propagate_original_service_exceptions(invoke) -> None:
    error = RuntimeError("Original service failure.")

    with pytest.raises(RuntimeError) as captured:
        invoke(ExplodingService(error))

    assert captured.value is error


def test_all_exported_contract_models_inherit_contract_model() -> None:
    exported_models = [
        getattr(contracts, name)
        for name in contracts.__all__
        if isinstance(getattr(contracts, name), type)
        and issubclass(getattr(contracts, name), BaseModel)
    ]

    assert exported_models
    assert all(issubclass(model, ContractModel) for model in exported_models)


def test_nested_contract_round_trips_through_json() -> None:
    contract = ConstructionPlanContract(
        id="example-plan",
        blueprint_id="example-world",
        blueprint_name="Example World",
        blueprint_fingerprint="a" * 64,
        schema_version="1.0",
        steps=(
            PlanStepContract(
                id="world:example-world:foundation",
                title="Prepare foundation",
                domain="world",
                target_id="example-world",
                description="Prepare the world foundation.",
                artifact_type="world-foundation",
                dependencies=(),
                input_fingerprint="b" * 64,
            ),
        ),
        project_id=None,
    )

    data = contract.to_dict()
    serialized = contract.to_json()
    decoded = json.loads(serialized)

    assert decoded == data
    assert ConstructionPlanContract.model_validate(decoded) == contract

    assert data["steps"][0]["dependencies"] == []
    assert data["project_id"] is None

    without_none = contract.to_dict(exclude_none=True)
    assert "project_id" not in without_none


def test_contract_model_rejects_unknown_fields() -> None:
    with pytest.raises(ValidationError):
        TaskContract(
            id="task-1",
            name="Example",
            description="Example task",
            status="queued",
            payload={},
            created_at="2026-01-01T00:00:00+00:00",
            updated_at="2026-01-01T00:00:00+00:00",
            unexpected="not allowed",
        )


def test_contract_model_prevents_top_level_field_reassignment() -> None:
    contract = TaskContract(
        id="task-1",
        name="Example",
        description="Example task",
        status="queued",
        payload={},
        created_at="2026-01-01T00:00:00+00:00",
        updated_at="2026-01-01T00:00:00+00:00",
    )

    with pytest.raises(ValidationError):
        contract.name = "Changed"


def test_contract_model_nested_mutable_values_are_shallowly_immutable() -> None:
    contract = TaskContract(
        id="task-1",
        name="Example",
        description="Example task",
        status="queued",
        payload={"source": "initial"},
        created_at="2026-01-01T00:00:00+00:00",
        updated_at="2026-01-01T00:00:00+00:00",
    )

    # Pydantic's frozen model prevents field reassignment, not mutation
    # inside nested dictionaries. This behavior is documented explicitly.
    contract.payload["source"] = "changed"

    assert contract.payload["source"] == "changed"


def test_contract_serialization_contains_json_compatible_values() -> None:
    contract = ConstructionPlanContract(
        id="example-plan",
        blueprint_id="example-world",
        blueprint_name="Example World",
        blueprint_fingerprint="a" * 64,
        schema_version="1.0",
        steps=(),
    )

    data = contract.to_dict()
    serialized = contract.to_json()

    assert isinstance(data, dict)
    assert data["steps"] == []
    assert json.loads(serialized) == data


def test_registry_service_remains_a_configuration_loading_boundary(
    tmp_path: Path,
) -> None:
    """Registry loading remains separate from application response contracts."""

    registry_files = {
        "tools.yaml": "tool",
        "models.yaml": "model",
        "datasets.yaml": "dataset",
    }

    for filename, kind in registry_files.items():
        (tmp_path / filename).write_text(
            f"kind: {kind}\nschema_version: '1.0'\nentries: []\n",
            encoding="utf-8",
        )

    service = RegistryService(tmp_path)
    registries = service.load_all()

    assert set(registries) == {"tools", "models", "datasets"}
    assert all(isinstance(registry, RegistryDocument) for registry in registries.values())
