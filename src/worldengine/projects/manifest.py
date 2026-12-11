"""Project manifest loading and writing."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import yaml
from pydantic import ValidationError

from worldengine.projects.models import ProjectManifest

PROJECT_MANIFEST_FILENAME = "wce-project.yaml"


def load_project_manifest(project_path: str | Path) -> ProjectManifest:
    """Load and validate the manifest in a project directory."""

    root = Path(project_path).expanduser().resolve()

    if not root.exists():
        raise FileNotFoundError(f"Project directory does not exist: {root}")

    if not root.is_dir():
        raise NotADirectoryError(f"Project path is not a directory: {root}")

    manifest_path = root / PROJECT_MANIFEST_FILENAME

    try:
        with manifest_path.open("r", encoding="utf-8") as file:
            raw_data: Any = yaml.safe_load(file)
    except OSError as exc:
        raise OSError(f"Unable to read project manifest: {manifest_path}") from exc

    if not isinstance(raw_data, dict):
        raise ValueError("Project manifest root must be a YAML mapping.")

    try:
        return ProjectManifest.model_validate(raw_data)
    except ValidationError as exc:
        raise ValueError(f"Project manifest validation failed:\n{exc}") from exc


def write_project_manifest(
    project_path: str | Path,
    manifest: ProjectManifest,
    *,
    overwrite: bool = True,
) -> Path:
    """Write a project manifest atomically."""

    root = Path(project_path).expanduser().resolve()

    if not root.exists():
        raise FileNotFoundError(f"Project directory does not exist: {root}")

    if not root.is_dir():
        raise NotADirectoryError(f"Project path is not a directory: {root}")

    destination = root / PROJECT_MANIFEST_FILENAME

    if destination.exists() and not overwrite:
        raise FileExistsError(f"Project manifest already exists: {destination}")

    temporary = destination.with_name(f".{destination.name}.tmp")
    serialized = yaml.safe_dump(
        manifest.model_dump(mode="json"),
        sort_keys=False,
        allow_unicode=True,
    )

    try:
        with temporary.open("w", encoding="utf-8", newline="\n") as file:
            file.write(serialized)
            file.flush()
            os.fsync(file.fileno())

        temporary.replace(destination)
    except Exception:
        temporary.unlink(missing_ok=True)
        raise

    return destination
