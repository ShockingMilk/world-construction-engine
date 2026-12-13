"""Immutable workspace and project context contracts."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from pydantic import Field, field_validator

from worldengine.application.contracts.common import ContractModel


def _resolve_context_path(value: Any) -> Path:
    """Normalize a context path to an expanded absolute path."""

    if isinstance(value, str | Path):
        return Path(value).expanduser().resolve()

    return value


class WorkspaceContext(ContractModel):
    """Identify the resolved workspace used by an application operation.

    The workspace root is a location identifier, not an authorization token.
    """

    workspace_root: Path

    @field_validator("workspace_root", mode="before")
    @classmethod
    def resolve_workspace_root(cls, value: Any) -> Path:
        return _resolve_context_path(value)


class ProjectContext(ContractModel):
    """Identify a project within a resolved WCE workspace.

    Project existence, registration, and availability must be checked by the
    application service performing an operation. Constructing this value does
    not establish that the caller is authorized to access the project.
    """

    workspace: WorkspaceContext
    project_id: str = Field(min_length=1, max_length=128)
    project_path: Path

    @field_validator("project_path", mode="before")
    @classmethod
    def resolve_project_path(cls, value: Any) -> Path:
        return _resolve_context_path(value)
