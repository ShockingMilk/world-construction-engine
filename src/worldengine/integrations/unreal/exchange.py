"""Versioned, validated exchange documents for Unreal Engine integration."""

from __future__ import annotations

import json
import os
import tempfile
from datetime import UTC, datetime
from hashlib import sha256
from pathlib import Path, PurePosixPath, PureWindowsPath
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from worldengine.blueprints import WorldBlueprint
from worldengine.planning import (
    ConstructionPlan,
    blueprint_fingerprint,
    plan_blueprint,
)
from worldengine.projects.manifest import load_project_manifest

FORMAT_ID = "wce.unreal.exchange"
FORMAT_VERSION = "1.0.0"
PRODUCER_NAME = "World Construction Engine"
PRODUCER_VERSION = "0.1.0"
PREVIEW_LAYOUT = "schematic-region-grid-v1"


def _canonical_json(value: Any) -> str:
    """Serialize JSON-compatible data deterministically."""

    return json.dumps(
        value,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    )


def _digest(value: Any) -> str:
    """Return a SHA-256 digest of canonical JSON data."""

    return sha256(_canonical_json(value).encode("utf-8")).hexdigest()


def _utc_now() -> str:
    return datetime.now(UTC).isoformat()


class StrictModel(BaseModel):
    """Base model for exchange data."""

    model_config = ConfigDict(extra="forbid", frozen=True)


class ProducerIdentity(StrictModel):
    name: Literal["World Construction Engine"] = PRODUCER_NAME
    version: str = PRODUCER_VERSION


class ProjectIdentity(StrictModel):
    id: str
    name: str
    description: str = ""


class BlueprintSource(StrictModel):
    id: str
    name: str
    schema_version: str
    fingerprint: str = Field(pattern=r"^[a-f0-9]{64}$")
    source_path: str
    units: Literal["metric", "imperial"]


class SpatialContract(StrictModel):
    """Describes the spatial authority and preview assumptions."""

    source_geometry_available: Literal[False] = False
    source_coordinates_available: Literal[False] = False
    unreal_length_unit: Literal["centimeters"] = "centimeters"
    preview_layout: Literal["schematic-region-grid-v1"] = PREVIEW_LAYOUT
    preview_is_authoritative_geography: Literal[False] = False
    notice: str = (
        "The source blueprint does not define geographic coordinates, "
        "boundaries, or terrain geometry. Region placement in this export "
        "is schematic and must not be treated as authoritative geography."
    )


class ConstructionPlanDocument(StrictModel):
    id: str
    project_id: str
    blueprint_id: str
    blueprint_fingerprint: str = Field(pattern=r"^[a-f0-9]{64}$")
    schema_version: str
    steps: list[dict[str, Any]]


class UnrealExchangeDocument(StrictModel):
    """Complete WCE-to-Unreal exchange document."""

    format_id: Literal["wce.unreal.exchange"] = FORMAT_ID
    format_version: Literal["1.0.0"] = FORMAT_VERSION
    export_id: str = Field(pattern=r"^[a-f0-9]{64}$")
    created_at: str
    producer: ProducerIdentity
    project: ProjectIdentity
    blueprint: BlueprintSource
    blueprint_document: dict[str, Any]
    construction_plan: ConstructionPlanDocument
    spatial: SpatialContract = Field(default_factory=SpatialContract)

    @model_validator(mode="after")
    def validate_internal_consistency(self) -> UnrealExchangeDocument:
        """Verify the embedded blueprint, plan, and identities agree."""

        # Validate the source path first so an unsafe path produces
        # its specific error instead of a generic export identity error.
        _validate_source_path(self.blueprint.source_path)

        # Validate the embedded blueprint and its fingerprint before
        # checking individual metadata fields. This ensures that changes
        # to the embedded blueprint are reported as fingerprint failures.
        validated_blueprint = WorldBlueprint.model_validate(self.blueprint_document)
        actual_fingerprint = blueprint_fingerprint(validated_blueprint)

        if actual_fingerprint != self.blueprint.fingerprint:
            raise ValueError("Embedded blueprint fingerprint does not match metadata.")

        # Check blueprint metadata consistency.
        if validated_blueprint.id != self.blueprint.id:
            raise ValueError("Embedded blueprint ID does not match blueprint metadata.")

        if validated_blueprint.name != self.blueprint.name:
            raise ValueError("Embedded blueprint name does not match blueprint metadata.")

        if validated_blueprint.schema_version != self.blueprint.schema_version:
            raise ValueError("Embedded blueprint schema version does not match metadata.")

        if validated_blueprint.units != self.blueprint.units:
            raise ValueError("Embedded blueprint units do not match metadata.")

        # Check that the construction plan belongs to this project
        # and blueprint revision.
        if self.construction_plan.project_id != self.project.id:
            raise ValueError("Construction plan project ID does not match project metadata.")

        if self.construction_plan.blueprint_id != self.blueprint.id:
            raise ValueError("Construction plan blueprint ID does not match blueprint metadata.")

        if self.construction_plan.blueprint_fingerprint != actual_fingerprint:
            raise ValueError("Construction plan fingerprint does not match the blueprint.")

        expected_plan = plan_blueprint(
            validated_blueprint,
            project_id=self.project.id,
        )

        if self.construction_plan.id != expected_plan.id:
            raise ValueError("Construction plan ID does not match the validated blueprint.")

        if self.construction_plan.steps != [step.to_dict() for step in expected_plan.steps]:
            raise ValueError("Construction plan steps do not match the validated blueprint.")

        # Export identity is checked last, after more specific validation.
        if self.export_id != calculate_export_id(
            self.model_dump(
                mode="json",
                exclude={"export_id", "created_at"},
            )
        ):
            raise ValueError("Export identity does not match the exchange contents.")

        return self


def _validate_source_path(value: str) -> None:
    """Reject absolute paths and paths that escape the project."""

    posix = PurePosixPath(value)
    windows = PureWindowsPath(value)

    if (
        not value.strip()
        or posix.is_absolute()
        or windows.is_absolute()
        or windows.drive
        or ".." in posix.parts
        or ".." in windows.parts
        or "\\" in value
    ):
        raise ValueError("Blueprint source path must be a safe project-relative POSIX path.")


def calculate_export_id(identity_payload: dict[str, Any]) -> str:
    """Calculate an export identity independent of its creation timestamp."""

    return _digest(identity_payload)


def create_exchange_document(
    project_path: str | Path,
    blueprint_path: str | Path,
) -> UnrealExchangeDocument:
    """Build a validated exchange document from a WCE project and blueprint."""

    root = Path(project_path).expanduser().resolve()
    source = Path(blueprint_path).expanduser().resolve()

    manifest = load_project_manifest(root)

    if not source.is_file():
        raise FileNotFoundError(f"Blueprint file does not exist: {source}")

    try:
        relative_source = source.relative_to(root).as_posix()
    except ValueError as exc:
        raise ValueError("Blueprint must be located inside the selected WCE project.") from exc

    _validate_source_path(relative_source)

    import yaml

    with source.open("r", encoding="utf-8") as file:
        raw_blueprint = yaml.safe_load(file)

    if not isinstance(raw_blueprint, dict):
        raise ValueError("Blueprint root must be a YAML mapping.")

    blueprint = WorldBlueprint.model_validate(raw_blueprint)
    fingerprint = blueprint_fingerprint(blueprint)

    plan: ConstructionPlan = plan_blueprint(
        blueprint,
        project_id=manifest.project.id,
    )

    identity_payload = {
        "format_id": FORMAT_ID,
        "format_version": FORMAT_VERSION,
        "producer": ProducerIdentity().model_dump(mode="json"),
        "project": {
            "id": manifest.project.id,
            "name": manifest.project.name,
            "description": manifest.project.description,
        },
        "blueprint": {
            "id": blueprint.id,
            "name": blueprint.name,
            "schema_version": blueprint.schema_version,
            "fingerprint": fingerprint,
            "source_path": relative_source,
            "units": blueprint.units,
        },
        "blueprint_document": blueprint.model_dump(mode="json"),
        "construction_plan": {
            "id": plan.id,
            "project_id": manifest.project.id,
            "blueprint_id": blueprint.id,
            "blueprint_fingerprint": fingerprint,
            "schema_version": plan.schema_version,
            "steps": [step.to_dict() for step in plan.steps],
        },
        "spatial": SpatialContract().model_dump(mode="json"),
    }

    export_id = calculate_export_id(identity_payload)

    return UnrealExchangeDocument.model_validate(
        {
            **identity_payload,
            "export_id": export_id,
            "created_at": _utc_now(),
        }
    )


def write_exchange_document(
    document: UnrealExchangeDocument,
    output_path: str | Path,
    *,
    overwrite: bool = False,
) -> Path:
    """Write an exchange document atomically."""

    destination = Path(output_path).expanduser().resolve()
    destination.parent.mkdir(parents=True, exist_ok=True)

    serialized = (
        json.dumps(
            document.model_dump(mode="json"),
            indent=2,
            ensure_ascii=False,
            allow_nan=False,
        )
        + "\n"
    )

    if not overwrite:
        # Exclusive creation prevents silently replacing an existing export.
        descriptor = os.open(
            destination,
            os.O_WRONLY | os.O_CREAT | os.O_EXCL,
            0o600,
        )
        try:
            with os.fdopen(
                descriptor,
                "w",
                encoding="utf-8",
                newline="\n",
            ) as file:
                file.write(serialized)
                file.flush()
                os.fsync(file.fileno())
        except Exception:
            destination.unlink(missing_ok=True)
            raise

        return destination

    temporary_path: Path | None = None

    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            newline="\n",
            dir=destination.parent,
            prefix=f".{destination.name}.",
            suffix=".tmp",
            delete=False,
        ) as file:
            temporary_path = Path(file.name)
            file.write(serialized)
            file.flush()
            os.fsync(file.fileno())

        temporary_path.replace(destination)

    except Exception:
        if temporary_path is not None:
            temporary_path.unlink(missing_ok=True)
        raise

    return destination


def load_exchange_document(
    path: str | Path,
) -> UnrealExchangeDocument:
    """Load and validate an exchange document from JSON."""

    source = Path(path)

    with source.open("r", encoding="utf-8") as file:
        raw = json.load(file)

    if not isinstance(raw, dict):
        raise ValueError("Exchange document root must be a JSON object.")

    return UnrealExchangeDocument.model_validate(raw)
