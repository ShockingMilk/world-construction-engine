"""Configuration loading and validation."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel, ConfigDict, Field, ValidationError


class ApplicationConfig(BaseModel):
    """Application-level configuration."""

    model_config = ConfigDict(extra="forbid")

    name: str = "World Construction Engine"
    version: str = "0.1.0"
    log_level: str = "INFO"


class StorageConfig(BaseModel):
    """Storage configuration."""

    model_config = ConfigDict(extra="forbid")

    workspace_root: Path = Path(".wce/workspace")
    external_storage_root: Path | None = None
    keep_state_internal: bool = True


class RegistryConfig(BaseModel):
    """Registry configuration."""

    model_config = ConfigDict(extra="forbid")

    directory: Path = Path("config/registry")


class ConstructionConfig(BaseModel):
    """Construction behavior configuration."""

    model_config = ConfigDict(extra="forbid")

    require_blueprint_validation: bool = True
    require_human_approval_for_specification_changes: bool = True


class EngineConfig(BaseModel):
    """Validated engine configuration."""

    model_config = ConfigDict(extra="forbid")

    application: ApplicationConfig = Field(default_factory=ApplicationConfig)
    storage: StorageConfig = Field(default_factory=StorageConfig)
    registry: RegistryConfig = Field(default_factory=RegistryConfig)
    construction: ConstructionConfig = Field(default_factory=ConstructionConfig)


@dataclass(frozen=True)
class Settings:
    """Resolved runtime settings."""

    config: EngineConfig
    project_root: Path
    config_path: Path | None

    @property
    def workspace_root(self) -> Path:
        return resolve_configured_path(
            self.config.storage.workspace_root,
            self.project_root,
        )

    @property
    def external_storage_root(self) -> Path | None:
        configured = self.config.storage.external_storage_root

        if configured is None:
            return None

        return resolve_configured_path(configured, self.project_root)

    @property
    def registry_dir(self) -> Path:
        return resolve_configured_path(
            self.config.registry.directory,
            self.project_root,
        )


def resolve_configured_path(path: Path, base: Path) -> Path:
    """Resolve a configured path without assuming a particular OS."""

    expanded = path.expanduser()

    if expanded.is_absolute():
        return expanded.resolve()

    return (base / expanded).resolve()


def _load_yaml(path: Path) -> dict[str, Any]:
    """Load a YAML configuration file."""

    try:
        with path.open("r", encoding="utf-8") as file:
            content = yaml.safe_load(file)
    except OSError as exc:
        raise OSError(f"Unable to read configuration file: {path}") from exc

    if content is None:
        return {}

    if not isinstance(content, dict):
        raise ValueError("Configuration root must be a YAML mapping.")

    return content


def load_settings(
    config_path: str | Path | None = None,
) -> Settings:
    """Load configuration from an explicit path or WCE_CONFIG."""

    selected_path = config_path

    if selected_path is None:
        selected_path = os.environ.get("WCE_CONFIG")

    if selected_path is None:
        project_root = Path.cwd().resolve()
        return Settings(
            config=EngineConfig(),
            project_root=project_root,
            config_path=None,
        )

    path = Path(selected_path).expanduser().resolve()

    if not path.is_file():
        raise FileNotFoundError(f"Configuration file does not exist: {path}")

    raw_config = _load_yaml(path)

    try:
        config = EngineConfig.model_validate(raw_config)
    except ValidationError as exc:
        raise ValueError(f"Invalid engine configuration: {exc}") from exc

    if path.parent.name == "config":
        project_root = path.parent.parent.resolve()
    else:
        project_root = path.parent.resolve()

    return Settings(
        config=config,
        project_root=project_root,
        config_path=path,
    )
