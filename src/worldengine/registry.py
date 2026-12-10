"""Third-party tool, model, and dataset registry."""

from __future__ import annotations

from pathlib import Path
from typing import Literal

import yaml
from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    ValidationError,
    field_validator,
)

RegistryKind = Literal["tool", "model", "dataset"]
RegistryStatus = Literal[
    "unassessed",
    "candidate",
    "approved",
    "deprecated",
    "blocked",
]


class RegistryEntry(BaseModel):
    """A third-party resource record."""

    model_config = ConfigDict(extra="forbid")

    id: str
    name: str
    provider: str
    version: str
    category: str
    purpose: str
    source_url: str

    license: str
    license_url: str | None = None

    status: RegistryStatus = "unassessed"

    platforms: list[str] = Field(default_factory=list)
    hardware_requirements: list[str] = Field(default_factory=list)

    attribution_required: bool = True
    attribution_text: str | None = None
    notes: str = ""


class RegistryDocument(BaseModel):
    """A validated registry file."""

    model_config = ConfigDict(extra="forbid")

    kind: RegistryKind
    schema_version: Literal["1.0"]
    entries: list[RegistryEntry] = Field(default_factory=list)

    @field_validator("entries")
    @classmethod
    def validate_unique_ids(
        cls,
        entries: list[RegistryEntry],
    ) -> list[RegistryEntry]:
        identifiers = [entry.id for entry in entries]

        if len(identifiers) != len(set(identifiers)):
            raise ValueError("Registry entry IDs must be unique.")

        return entries


def load_registry(path: str | Path) -> RegistryDocument:
    """Load and validate a registry file."""

    registry_path = Path(path)

    try:
        with registry_path.open("r", encoding="utf-8") as file:
            raw_data = yaml.safe_load(file)
    except OSError as exc:
        raise OSError(f"Unable to read registry: {registry_path}") from exc

    if not isinstance(raw_data, dict):
        raise ValueError("Registry root must be a YAML mapping.")

    try:
        return RegistryDocument.model_validate(raw_data)
    except ValidationError as exc:
        raise ValueError(f"Registry validation failed:\n{exc}") from exc


def load_registry_directory(directory: str | Path) -> dict[str, RegistryDocument]:
    """Load all supported registry files from a directory."""

    root = Path(directory)

    expected_files = {
        "tools": "tools.yaml",
        "models": "models.yaml",
        "datasets": "datasets.yaml",
    }

    results: dict[str, RegistryDocument] = {}

    for key, filename in expected_files.items():
        path = root / filename

        if not path.is_file():
            raise FileNotFoundError(f"Missing registry file: {path}")

        registry = load_registry(path)
        expected_kind = key[:-1]

        if registry.kind != expected_kind:
            raise ValueError(
                f"{filename} declares kind '{registry.kind}', "
                f"expected '{expected_kind}'."
            )

        results[key] = registry

    return results