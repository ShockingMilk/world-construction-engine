"""Validated project models."""

from __future__ import annotations

import re
from datetime import UTC, datetime
from typing import Literal
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field, field_validator

PROJECT_ID_PATTERN = re.compile(r"^[a-f0-9-]{36}$")


def utc_timestamp() -> str:
    """Return a timezone-aware ISO timestamp."""

    return datetime.now(UTC).isoformat()


class ProjectDefinition(BaseModel):
    """Human-readable project identity and description."""

    model_config = ConfigDict(extra="forbid")

    id: str = Field(default_factory=lambda: str(uuid4()))
    name: str = Field(min_length=1, max_length=200)
    description: str = Field(default="", max_length=4000)
    created_at: str = Field(default_factory=utc_timestamp)
    updated_at: str = Field(default_factory=utc_timestamp)

    @field_validator("id")
    @classmethod
    def validate_id(cls, value: str) -> str:
        if not PROJECT_ID_PATTERN.fullmatch(value):
            raise ValueError("Project ID must be a UUID.")
        return value

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: str) -> str:
        normalized = value.strip()
        if not normalized:
            raise ValueError("Project name cannot be empty.")
        return normalized


class BlueprintDirectory(BaseModel):
    """Project-relative blueprint directory configuration."""

    model_config = ConfigDict(extra="forbid")

    directory: str = "blueprints"


class AssetDirectory(BaseModel):
    """Project asset storage configuration."""

    model_config = ConfigDict(extra="forbid")

    storage_mode: Literal["project", "external"] = "project"
    directory: str = "assets"


class ProjectManifest(BaseModel):
    """Portable project manifest stored at the project root."""

    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["1.0"] = "1.0"
    project: ProjectDefinition
    blueprints: BlueprintDirectory = Field(default_factory=BlueprintDirectory)
    assets: AssetDirectory = Field(default_factory=AssetDirectory)

    @field_validator("blueprints")
    @classmethod
    def validate_blueprint_directory(
        cls,
        value: BlueprintDirectory,
    ) -> BlueprintDirectory:
        _validate_relative_directory(value.directory, "Blueprint")
        return value

    @field_validator("assets")
    @classmethod
    def validate_asset_directory(
        cls,
        value: AssetDirectory,
    ) -> AssetDirectory:
        _validate_relative_directory(value.directory, "Asset")
        return value


def _validate_relative_directory(value: str, label: str) -> None:
    from pathlib import PurePosixPath, PureWindowsPath

    normalized = value.replace("\\", "/")
    posix = PurePosixPath(normalized)
    windows = PureWindowsPath(value)

    if (
        not normalized.strip()
        or posix.is_absolute()
        or windows.is_absolute()
        or windows.drive
        or ".." in posix.parts
        or ".." in windows.parts
    ):
        raise ValueError(f"{label} directory must be a safe relative path.")


class ProjectMetadata(BaseModel):
    """Project registration information held by the engine catalog."""

    model_config = ConfigDict(extra="forbid")

    project_id: str
    name: str
    description: str
    project_path: str
    created_at: str
    updated_at: str
    available: bool
