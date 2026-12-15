"""Tests for shared application contracts and errors."""

from __future__ import annotations

from pathlib import Path

import pytest
from pydantic import ValidationError

from worldengine.application import (
    ApplicationContextError,
    ApplicationOperationError,
    ApplicationValidationError,
    ContractModel,
    PersistenceError,
    ProjectContext,
    ResourceConflictError,
    ResourceNotFoundError,
    StorageError,
    WCEApplicationError,
    WorkspaceContext,
)


class SampleContract(ContractModel):
    """Small contract used to verify shared model behavior."""

    name: str
    description: str | None = None


def test_contract_model_strips_strings_and_serializes() -> None:
    contract = SampleContract(
        name="  Example  ",
        description="  A description  ",
    )

    assert contract.name == "Example"
    assert contract.description == "A description"
    assert contract.to_dict() == {
        "name": "Example",
        "description": "A description",
    }
    assert '"name":"Example"' in contract.to_json()


def test_contract_model_rejects_unknown_fields() -> None:
    with pytest.raises(ValidationError):
        SampleContract(
            name="Example",
            unexpected="not allowed",
        )


def test_contract_model_prevents_field_reassignment() -> None:
    contract = SampleContract(name="Example")

    with pytest.raises(ValidationError):
        contract.name = "Changed"


def test_contract_model_supports_explicit_field_exclusion() -> None:
    contract = SampleContract(name="Example")

    assert contract.to_dict(exclude_unset=True) == {
        "name": "Example",
    }


def test_contract_model_serializes_paths_as_strings(tmp_path: Path) -> None:
    class PathContract(ContractModel):
        path: Path

    source_path = tmp_path / "wce-contract-test"
    contract = PathContract(path=source_path)
    serialized_path = contract.to_dict()["path"]

    assert isinstance(serialized_path, str)
    assert serialized_path == str(source_path)


def test_workspace_context_resolves_workspace_path(tmp_path: Path) -> None:
    context = WorkspaceContext(workspace_root=tmp_path / "workspace")

    assert context.workspace_root.is_absolute()
    assert context.workspace_root == (tmp_path / "workspace").resolve()


def test_project_context_resolves_project_path(tmp_path: Path) -> None:
    workspace = WorkspaceContext(workspace_root=tmp_path / "workspace")
    project_path = tmp_path / "projects" / "sample"

    context = ProjectContext(
        workspace=workspace,
        project_id="sample-project-id",
        project_path=project_path,
    )

    assert context.workspace == workspace
    assert context.project_id == "sample-project-id"
    assert context.project_path == project_path.resolve()


def test_project_context_rejects_empty_project_identity(tmp_path: Path) -> None:
    workspace = WorkspaceContext(workspace_root=tmp_path / "workspace")

    with pytest.raises(ValidationError):
        ProjectContext(
            workspace=workspace,
            project_id="   ",
            project_path=tmp_path / "project",
        )


def test_context_models_are_immutable(tmp_path: Path) -> None:
    workspace = WorkspaceContext(workspace_root=tmp_path / "workspace")

    with pytest.raises(ValidationError):
        workspace.workspace_root = tmp_path / "changed"


@pytest.mark.parametrize(
    ("error_type", "expected_code"),
    [
        (WCEApplicationError, "application_error"),
        (ApplicationValidationError, "validation_error"),
        (ResourceNotFoundError, "not_found"),
        (ResourceConflictError, "conflict"),
        (ApplicationContextError, "context_error"),
        (StorageError, "storage_error"),
        (PersistenceError, "persistence_error"),
        (ApplicationOperationError, "operation_error"),
    ],
)
def test_application_error_default_codes(
    error_type: type[WCEApplicationError],
    expected_code: str,
) -> None:
    error = error_type("The operation failed.")

    assert error.code == expected_code
    assert str(error) == "The operation failed."


def test_application_error_serializes_resource_metadata() -> None:
    error = ResourceNotFoundError(
        "Project was not found.",
        resource_type="project",
        resource_id="project-123",
        details={"lookup": "project catalog"},
    )

    assert error.to_dict() == {
        "code": "not_found",
        "message": "Project was not found.",
        "resource_type": "project",
        "resource_id": "project-123",
        "details": {"lookup": "project catalog"},
    }


def test_application_error_supports_explicit_stable_code() -> None:
    error = WCEApplicationError(
        "The operation failed.",
        code="custom_operation_failure",
    )

    assert error.code == "custom_operation_failure"


def test_application_error_rejects_empty_explicit_code() -> None:
    with pytest.raises(ValueError, match="cannot be empty"):
        WCEApplicationError(
            "The operation failed.",
            code="   ",
        )
