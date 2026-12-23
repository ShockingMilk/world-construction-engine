"""Validated Unreal-to-WCE generation result manifests."""

from __future__ import annotations

import json
import os
import tempfile
from datetime import UTC, datetime
from enum import Enum
from hashlib import sha256
from pathlib import Path, PurePosixPath
from typing import Any, Literal
from uuid import UUID

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
    model_validator,
)

from worldengine.integrations.unreal.exchange import UnrealExchangeDocument

RESULT_FORMAT_ID = "wce.unreal.result"
RESULT_FORMAT_VERSION = "1.0.0"
RESULT_FORMAT_VERSION_V2 = "2.0.0"
BRIDGE_VERSION = "0.1.0"


def _canonical_json(value: Any) -> str:
    """Serialize values deterministically for identity hashing."""

    def serialize(value: Any) -> str:
        if isinstance(value, datetime):
            if value.tzinfo is None or value.utcoffset() is None:
                raise ValueError("Identity timestamps must be timezone-aware.")
            return value.isoformat()

        if isinstance(value, UUID):
            return str(value)

        if isinstance(value, Enum):
            return value.value

        raise TypeError(f"Object of type {type(value).__name__} is not JSON serializable")

    return json.dumps(
        value,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        default=serialize,
    )


def _digest(value: Any) -> str:
    """Return a SHA-256 digest of canonical JSON data."""

    return sha256(_canonical_json(value).encode("utf-8")).hexdigest()


def calculate_result_id(payload: dict[str, Any]) -> str:
    """Calculate a version 1.0.0 result identity."""

    return _digest(payload)


def _validate_uuid(value: str, label: str) -> str:
    """Validate a UUID string while preserving its original representation."""

    try:
        UUID(value)
    except (ValueError, TypeError, AttributeError) as exc:
        raise ValueError(f"{label} must be a valid UUID.") from exc

    return value


def _validate_unreal_package_path(value: str, label: str) -> str:
    """Validate an absolute Unreal package path."""

    if not value.startswith("/"):
        raise ValueError(f"{label} must be an absolute Unreal package path.")

    if "\\" in value or ".." in PurePosixPath(value).parts:
        raise ValueError(f"{label} contains an invalid path.")

    if "." in value:
        raise ValueError(f"{label} must be a package path, not an object path.")

    return value


def _validate_unreal_object_path(value: str, label: str) -> str:
    """Validate an absolute Unreal object path."""

    if not value.startswith("/") or "." not in value:
        raise ValueError(f"{label} must be an absolute Unreal object path.")

    if "\\" in value or ".." in PurePosixPath(value).parts:
        raise ValueError(f"{label} contains an invalid path.")

    return value


class StrictResultModel(BaseModel):
    """Base model for immutable, strict result documents."""

    model_config = ConfigDict(
        extra="forbid",
        frozen=True,
    )


# ---------------------------------------------------------------------------
# Version 1.0.0
# ---------------------------------------------------------------------------


class GeneratedRegionActor(StrictResultModel):
    """Reference to a generated Unreal region actor."""

    region_id: str = Field(min_length=1)
    region_name: str = Field(min_length=1)
    actor_label: str = Field(min_length=1)
    object_path: str = Field(min_length=1)

    @model_validator(mode="after")
    def validate_object_path(self) -> GeneratedRegionActor:
        _validate_unreal_object_path(
            self.object_path,
            "Generated actor object path",
        )
        return self


class UnrealResultDocument(StrictResultModel):
    """Version 1.0.0 Unreal generation result."""

    format_id: Literal["wce.unreal.result"] = RESULT_FORMAT_ID
    format_version: Literal["1.0.0"] = RESULT_FORMAT_VERSION

    result_id: str = Field(pattern=r"^[a-f0-9]{64}$")
    generated_at: str

    project_id: str = Field(min_length=1)
    project_name: str = Field(min_length=1)

    blueprint_id: str = Field(min_length=1)
    blueprint_fingerprint: str = Field(pattern=r"^[a-f0-9]{64}$")

    source_export_id: str = Field(pattern=r"^[a-f0-9]{64}$")

    source_exchange_format_id: Literal["wce.unreal.exchange"] = "wce.unreal.exchange"
    source_exchange_format_version: Literal["1.0.0"] = "1.0.0"

    unreal_engine_version: str = Field(min_length=1)
    wcebridge_version: str = Field(min_length=1)

    spatial_layout: Literal["schematic-region-grid-v1"]

    level_package: str = Field(min_length=1)

    generated_actors: list[GeneratedRegionActor]

    @model_validator(mode="after")
    def validate_identity(self) -> UnrealResultDocument:
        ids = [actor.region_id for actor in self.generated_actors]

        if len(ids) != len(set(ids)):
            raise ValueError("Generated actor region IDs must be unique.")

        paths = [actor.object_path for actor in self.generated_actors]

        if len(paths) != len(set(paths)):
            raise ValueError("Generated actor object paths must be unique.")

        _validate_unreal_package_path(
            self.level_package,
            "Level package",
        )

        expected_prefix = self.level_package + "."

        if any(not path.startswith(expected_prefix) for path in paths):
            raise ValueError(
                "Generated actor object paths must match the reported level package identity."
            )

        expected_identity = calculate_result_id(
            self.model_dump(
                mode="json",
                exclude={
                    "result_id",
                    "generated_at",
                },
            )
        )

        if self.result_id != expected_identity:
            raise ValueError("Result identity does not match the result contents.")

        return self


# ---------------------------------------------------------------------------
# Version 2.0.0 shared primitives
# ---------------------------------------------------------------------------


class Vector3(StrictResultModel):
    """Three-dimensional numeric vector."""

    x: float
    y: float
    z: float

    @field_validator("x", "y", "z")
    @classmethod
    def validate_finite(cls, value: float) -> float:
        if not __import__("math").isfinite(value):
            raise ValueError("Vector values must be finite.")

        return value


class Rotation3(StrictResultModel):
    """Unreal rotation in degrees."""

    pitch: float
    yaw: float
    roll: float

    @field_validator("pitch", "yaw", "roll")
    @classmethod
    def validate_finite(cls, value: float) -> float:
        if not __import__("math").isfinite(value):
            raise ValueError("Rotation values must be finite.")

        return value


class Transform3(StrictResultModel):
    """Three-dimensional transform."""

    location: Vector3
    rotation: Rotation3
    scale: Vector3

    @model_validator(mode="after")
    def validate_scale(self) -> Transform3:
        if self.scale.x == 0 or self.scale.y == 0 or self.scale.z == 0:
            raise ValueError("Transform scale components cannot be zero.")

        return self


class CoordinateSystem(StrictResultModel):
    """Explicit coordinate conventions for spatial data."""

    handedness: Literal["left"] = "left"
    up_axis: Literal["Z"] = "Z"
    length_unit: Literal["centimeters"] = "centimeters"
    rotation_unit: Literal["degrees"] = "degrees"
    coordinate_space: Literal["world"] = "world"


class Bounds3(StrictResultModel):
    """Axis-aligned world-space object bounds."""

    world_min: Vector3
    world_max: Vector3
    dimensions: Vector3

    @model_validator(mode="after")
    def validate_bounds(self) -> Bounds3:
        if (
            self.world_min.x > self.world_max.x
            or self.world_min.y > self.world_max.y
            or self.world_min.z > self.world_max.z
        ):
            raise ValueError("Bounds minimum coordinates cannot exceed maximum coordinates.")

        if self.dimensions.x < 0 or self.dimensions.y < 0 or self.dimensions.z < 0:
            raise ValueError("Bounds dimensions cannot be negative.")

        return self


class AssetReference(StrictResultModel):
    """Reference to an Unreal asset."""

    object_path: str = Field(min_length=1)
    asset_class: str = Field(min_length=1)

    package_name: str | None = None
    content_hash: str | None = Field(
        default=None,
        pattern=r"^[a-f0-9]{64}$",
    )

    @field_validator("object_path")
    @classmethod
    def validate_path(cls, value: str) -> str:
        return _validate_unreal_object_path(
            value,
            "Asset object path",
        )


class MaterialAssignment(StrictResultModel):
    """Material assignment for a component slot."""

    slot_index: int = Field(ge=0)
    slot_name: str = Field(min_length=1)
    material: AssetReference


class ComponentSnapshot(StrictResultModel):
    """Captured state of an Unreal actor component."""

    component_id: str = Field(min_length=1)
    component_name: str = Field(min_length=1)
    component_class: str = Field(min_length=1)

    relative_transform: Transform3 | None = None

    mesh: AssetReference | None = None

    materials: list[MaterialAssignment] = Field(default_factory=list)

    bounds: Bounds3 | None = None

    properties: dict[str, Any] = Field(default_factory=dict)

    @field_validator("component_id")
    @classmethod
    def validate_component_id(cls, value: str) -> str:
        return _validate_uuid(value, "Component ID")


class AttachmentSnapshot(StrictResultModel):
    """Parent-child attachment relationship."""

    parent_object_id: str = Field(min_length=1)
    socket_name: str | None = None


# ---------------------------------------------------------------------------
# Version 2.0.0 generation baseline
# ---------------------------------------------------------------------------


class BaselineObject(StrictResultModel):
    """Original intended state of one generated WCE object."""

    object_id: str = Field(min_length=1)
    object_type: str = Field(min_length=1)

    source_blueprint_id: str = Field(min_length=1)
    source_object_id: str = Field(min_length=1)

    intended_transform: Transform3

    intended_dimensions: Vector3 | None = None

    generation_properties: dict[str, Any] = Field(default_factory=dict)


class GenerationBaseline(StrictResultModel):
    """Immutable original generation instructions."""

    baseline_id: str = Field(pattern=r"^[a-f0-9]{64}$")

    coordinate_system: CoordinateSystem

    objects: list[BaselineObject]

    @model_validator(mode="after")
    def validate_baseline_identity(self) -> GenerationBaseline:
        object_ids = [item.object_id for item in self.objects]

        if len(object_ids) != len(set(object_ids)):
            raise ValueError("Generation baseline object IDs must be unique.")

        source_ids = [item.source_object_id for item in self.objects]

        if len(source_ids) != len(set(source_ids)):
            raise ValueError("Generation baseline source object IDs must be unique.")

        expected = calculate_baseline_id(
            self.model_dump(
                mode="json",
                exclude={"baseline_id"},
            )
        )

        if self.baseline_id != expected:
            raise ValueError("Generation baseline identity does not match its contents.")

        return self


def calculate_baseline_id(
    payload: dict[str, Any],
) -> str:
    """Calculate deterministic baseline identity."""

    return _digest(payload)


# ---------------------------------------------------------------------------
# Version 2.0.0 generation metadata
# ---------------------------------------------------------------------------


class GenerationMetadata(StrictResultModel):
    """Identity and provenance of one Unreal generation operation."""

    generation_id: str = Field(min_length=1)

    generated_at: datetime

    generation_method: str = Field(min_length=1)

    initial_level_package: str = Field(min_length=1)

    @field_validator("generation_id")
    @classmethod
    def validate_generation_id(cls, value: str) -> str:
        return _validate_uuid(value, "Generation ID")

    @field_validator("initial_level_package")
    @classmethod
    def validate_initial_level(cls, value: str) -> str:
        return _validate_unreal_package_path(
            value,
            "Initial level package",
        )

    @field_validator("generated_at")
    @classmethod
    def require_timezone(cls, value: datetime) -> datetime:
        if value.tzinfo is None:
            raise ValueError("Generation timestamp must include a timezone.")

        return value


class ResultProvenance(StrictResultModel):
    """WCE and Unreal identities associated with a result."""

    project_id: str = Field(min_length=1)
    project_name: str = Field(min_length=1)

    blueprint_id: str = Field(min_length=1)
    blueprint_fingerprint: str = Field(pattern=r"^[a-f0-9]{64}$")

    source_export_id: str = Field(pattern=r"^[a-f0-9]{64}$")

    source_exchange_format_id: Literal["wce.unreal.exchange"]
    source_exchange_format_version: str = Field(min_length=1)

    unreal_engine_version: str = Field(min_length=1)
    wcebridge_version: str = Field(min_length=1)


# ---------------------------------------------------------------------------
# Version 2.0.0 scene snapshot
# ---------------------------------------------------------------------------


class SceneObjectIdentity(StrictResultModel):
    """Persistent identity of an Unreal scene object."""

    origin: Literal[
        "wce_generated",
        "unreal_created",
    ]

    bridge_id: str = Field(min_length=1)

    source_blueprint_id: str | None = None
    source_object_id: str | None = None

    @field_validator("bridge_id")
    @classmethod
    def validate_bridge_id(cls, value: str) -> str:
        return _validate_uuid(value, "Bridge ID")

    @model_validator(mode="after")
    def validate_source_identity(self) -> SceneObjectIdentity:
        if self.origin == "wce_generated":
            if not self.source_blueprint_id:
                raise ValueError("WCE-generated objects require a source blueprint ID.")

            if not self.source_object_id:
                raise ValueError("WCE-generated objects require a source object ID.")

        if self.origin == "unreal_created":
            if self.source_blueprint_id is not None or self.source_object_id is not None:
                raise ValueError("Unreal-created objects cannot claim WCE source identity.")

        return self


class SceneObjectSnapshot(StrictResultModel):
    """Captured state of one tracked Unreal actor."""

    object_id: str = Field(min_length=1)
    object_type: str = Field(min_length=1)

    identity: SceneObjectIdentity

    actor_label: str = Field(min_length=1)
    object_path: str = Field(min_length=1)

    transform: Transform3

    bounds: Bounds3 | None = None

    components: list[ComponentSnapshot] = Field(default_factory=list)

    attachments: list[AttachmentSnapshot] = Field(default_factory=list)

    properties: dict[str, Any] = Field(default_factory=dict)

    @field_validator("object_path")
    @classmethod
    def validate_object_path(cls, value: str) -> str:
        return _validate_unreal_object_path(
            value,
            "Scene object path",
        )

    @model_validator(mode="after")
    def validate_component_identity(self) -> SceneObjectSnapshot:
        component_ids = [component.component_id for component in self.components]

        if len(component_ids) != len(set(component_ids)):
            raise ValueError("Component IDs must be unique within a scene object.")

        return self


class SceneSnapshot(StrictResultModel):
    """Immutable capture of the tracked Unreal scene."""

    snapshot_id: str = Field(pattern=r"^[a-f0-9]{64}$")

    captured_at: datetime

    level_package: str = Field(min_length=1)

    coordinate_system: CoordinateSystem

    objects: list[SceneObjectSnapshot]

    @field_validator("captured_at")
    @classmethod
    def require_timezone(cls, value: datetime) -> datetime:
        if value.tzinfo is None:
            raise ValueError("Snapshot timestamp must include a timezone.")

        return value

    @field_validator("level_package")
    @classmethod
    def validate_level_package(cls, value: str) -> str:
        return _validate_unreal_package_path(
            value,
            "Snapshot level package",
        )

    @model_validator(mode="after")
    def validate_snapshot_identity(self) -> SceneSnapshot:
        object_ids = [item.object_id for item in self.objects]

        if len(object_ids) != len(set(object_ids)):
            raise ValueError("Scene snapshot object IDs must be unique.")

        bridge_ids = [item.identity.bridge_id for item in self.objects]

        if len(bridge_ids) != len(set(bridge_ids)):
            raise ValueError("Scene snapshot Bridge IDs must be unique.")

        object_paths = [item.object_path for item in self.objects]

        if len(object_paths) != len(set(object_paths)):
            raise ValueError("Scene snapshot object paths must be unique.")

        expected_prefix = self.level_package + "."

        if any(not path.startswith(expected_prefix) for path in object_paths):
            raise ValueError(
                "Scene snapshot identity integrity failure: "
                "object paths must belong to the reported level package."
            )

        object_id_set = set(object_ids)

        for item in self.objects:
            for attachment in item.attachments:
                if attachment.parent_object_id not in object_id_set:
                    raise ValueError(
                        "Scene attachment references an unknown parent object: "
                        + attachment.parent_object_id
                    )

                if attachment.parent_object_id == item.object_id:
                    raise ValueError("A scene object cannot be attached to itself.")

        expected = calculate_snapshot_id(
            self.model_dump(
                mode="json",
                exclude={
                    "snapshot_id",
                    "captured_at",
                },
            )
        )

        if self.snapshot_id != expected:
            raise ValueError("Scene snapshot identity does not match its contents.")

        return self


def calculate_snapshot_id(
    payload: dict[str, Any],
) -> str:
    """Calculate deterministic scene snapshot identity."""

    return _digest(payload)


# ---------------------------------------------------------------------------
# Version 2.0.0 result document
# ---------------------------------------------------------------------------


class UnrealResultDocumentV2(StrictResultModel):
    """Version 2.0.0 Unreal generation and scene capture result."""

    format_id: Literal["wce.unreal.result"] = RESULT_FORMAT_ID

    format_version: Literal["2.0.0"] = RESULT_FORMAT_VERSION_V2

    result_id: str = Field(pattern=r"^[a-f0-9]{64}$")

    provenance: ResultProvenance

    generation: GenerationMetadata

    generation_baseline: GenerationBaseline

    scene_snapshot: SceneSnapshot

    @model_validator(mode="after")
    def validate_result_identity(self) -> UnrealResultDocumentV2:
        expected = calculate_v2_result_id(
            self.model_dump(
                mode="json",
                exclude={"result_id"},
            )
        )

        if self.result_id != expected:
            raise ValueError("Version 2.0.0 result identity does not match its contents.")

        if self.scene_snapshot.coordinate_system != self.generation_baseline.coordinate_system:
            raise ValueError("Generation baseline and scene snapshot coordinate systems differ.")

        return self

    # Compatibility properties for the existing WCE registration workflow.

    @property
    def project_id(self) -> str:
        return self.provenance.project_id

    @property
    def project_name(self) -> str:
        return self.provenance.project_name

    @property
    def blueprint_id(self) -> str:
        return self.provenance.blueprint_id

    @property
    def blueprint_fingerprint(self) -> str:
        return self.provenance.blueprint_fingerprint

    @property
    def source_export_id(self) -> str:
        return self.provenance.source_export_id

    @property
    def unreal_engine_version(self) -> str:
        return self.provenance.unreal_engine_version

    @property
    def wcebridge_version(self) -> str:
        return self.provenance.wcebridge_version

    @property
    def level_package(self) -> str:
        return self.scene_snapshot.level_package

    @property
    def generated_actors(self) -> list[SceneObjectSnapshot]:
        """Compatibility view used by the existing registration workflow."""

        return self.scene_snapshot.objects

    @property
    def generation_id(self) -> str:
        return self.generation.generation_id

    @property
    def baseline_id(self) -> str:
        return self.generation_baseline.baseline_id

    @property
    def snapshot_id(self) -> str:
        return self.scene_snapshot.snapshot_id


def calculate_v2_result_id(
    payload: dict[str, Any],
) -> str:
    """Calculate deterministic version 2.0.0 result identity.

    Generation and capture timestamps are intentionally excluded.
    Generation identity, baseline identity, snapshot identity, provenance,
    and all other content remain part of the result identity.
    """

    normalized = json.loads(_canonical_json(payload))

    generation = normalized.get("generation")

    if isinstance(generation, dict):
        generation.pop("generated_at", None)

    snapshot = normalized.get("scene_snapshot")

    if isinstance(snapshot, dict):
        snapshot.pop("captured_at", None)

    return _digest(normalized)


def create_result_document_v2(
    *,
    provenance: dict[str, Any],
    generation: dict[str, Any],
    baseline: dict[str, Any],
    snapshot: dict[str, Any],
) -> UnrealResultDocumentV2:
    """Create and validate a version 2.0.0 result document.

    The caller supplies the baseline and snapshot content without their
    calculated IDs. This function calculates all deterministic identities.
    """

    baseline_payload = dict(baseline)
    baseline_payload.pop("baseline_id", None)

    baseline_id = calculate_baseline_id(baseline_payload)

    baseline_document = {
        **baseline_payload,
        "baseline_id": baseline_id,
    }

    snapshot_payload = dict(snapshot)
    snapshot_payload.pop("snapshot_id", None)

    snapshot_id = calculate_snapshot_id(
        {key: value for key, value in snapshot_payload.items() if key != "captured_at"}
    )

    snapshot_document = {
        **snapshot_payload,
        "snapshot_id": snapshot_id,
    }

    identity_payload = {
        "format_id": RESULT_FORMAT_ID,
        "format_version": RESULT_FORMAT_VERSION_V2,
        "provenance": provenance,
        "generation": generation,
        "generation_baseline": baseline_document,
        "scene_snapshot": snapshot_document,
    }

    result_id = calculate_v2_result_id(identity_payload)

    return UnrealResultDocumentV2.model_validate(
        {
            **identity_payload,
            "result_id": result_id,
        }
    )


# ---------------------------------------------------------------------------
# Version 1.0.0 creation
# ---------------------------------------------------------------------------


def create_result_document(
    *,
    exchange: UnrealExchangeDocument,
    unreal_engine_version: str,
    level_package: str,
    generated_actors: list[dict[str, str]],
    generated_at: str | None = None,
) -> UnrealResultDocument:
    """Create a deterministic version 1.0.0 result."""

    payload = {
        "format_id": RESULT_FORMAT_ID,
        "format_version": RESULT_FORMAT_VERSION,
        "project_id": exchange.project.id,
        "project_name": exchange.project.name,
        "blueprint_id": exchange.blueprint.id,
        "blueprint_fingerprint": exchange.blueprint.fingerprint,
        "source_export_id": exchange.export_id,
        "source_exchange_format_id": exchange.format_id,
        "source_exchange_format_version": exchange.format_version,
        "unreal_engine_version": unreal_engine_version,
        "wcebridge_version": BRIDGE_VERSION,
        "spatial_layout": exchange.spatial.preview_layout,
        "level_package": level_package,
        "generated_actors": generated_actors,
    }

    return UnrealResultDocument.model_validate(
        {
            **payload,
            "result_id": calculate_result_id(payload),
            "generated_at": generated_at or datetime.now(UTC).isoformat(),
        }
    )


# ---------------------------------------------------------------------------
# Exchange validation
# ---------------------------------------------------------------------------


def validate_result_against_exchange(
    result: UnrealResultDocument | UnrealResultDocumentV2,
    exchange: UnrealExchangeDocument,
) -> None:
    """Require exact provenance and source-object correspondence."""

    checks = (
        (
            result.project_id,
            exchange.project.id,
            "project ID",
        ),
        (
            result.blueprint_id,
            exchange.blueprint.id,
            "blueprint ID",
        ),
        (
            result.blueprint_fingerprint,
            exchange.blueprint.fingerprint,
            "blueprint fingerprint",
        ),
        (
            result.source_export_id,
            exchange.export_id,
            "source export ID",
        ),
    )

    for actual, expected, label in checks:
        if actual != expected:
            raise ValueError(f"Unreal result {label} does not match the exchange document.")

    if isinstance(result, UnrealResultDocument):
        if result.spatial_layout != exchange.spatial.preview_layout:
            raise ValueError("Unreal result spatial layout does not match the exchange document.")

        expected_regions = {
            region["id"]: region["name"]
            for region in exchange.blueprint_document.get("regions", [])
        }

        actual_regions = {actor.region_id: actor.region_name for actor in result.generated_actors}

        if actual_regions != expected_regions:
            raise ValueError("Unreal result regions do not exactly match the source blueprint.")

        return

    if (
        result.provenance.source_exchange_format_id != exchange.format_id
        or result.provenance.source_exchange_format_version != exchange.format_version
    ):
        raise ValueError(
            "Unreal result source exchange format does not match the exchange document."
        )

    expected_regions = {region["id"] for region in exchange.blueprint_document.get("regions", [])}

    baseline_regions = {
        item.source_object_id
        for item in result.generation_baseline.objects
        if item.object_type == "region" and item.source_blueprint_id == exchange.blueprint.id
    }

    if baseline_regions != expected_regions:
        raise ValueError(
            "Version 2.0.0 generation baseline regions do not exactly match the source blueprint."
        )

    for item in result.generation_baseline.objects:
        if item.source_blueprint_id != exchange.blueprint.id:
            raise ValueError("Generation baseline references an unexpected source blueprint.")

    baseline_by_object_id = {item.object_id: item for item in result.generation_baseline.objects}

    for item in result.scene_snapshot.objects:
        if item.identity.origin != "wce_generated":
            continue

        baseline_item = baseline_by_object_id.get(item.object_id)

        if baseline_item is None:
            raise ValueError(
                "WCE-generated scene object does not exist in the generation baseline: "
                + item.object_id
            )

        if (
            item.identity.source_blueprint_id != baseline_item.source_blueprint_id
            or item.identity.source_object_id != baseline_item.source_object_id
        ):
            raise ValueError("Scene object source identity does not match its generation baseline.")


# ---------------------------------------------------------------------------
# Version dispatch and file operations
# ---------------------------------------------------------------------------


def load_result_document(
    path: str | Path,
) -> UnrealResultDocument | UnrealResultDocumentV2:
    """Load and validate a supported Unreal result version."""

    source = Path(path)

    with source.open("r", encoding="utf-8") as file:
        raw = json.load(file)

    if not isinstance(raw, dict):
        raise ValueError("Unreal result document root must be a JSON object.")

    version = raw.get("format_version")

    if version == RESULT_FORMAT_VERSION:
        return UnrealResultDocument.model_validate(raw)

    if version == RESULT_FORMAT_VERSION_V2:
        return UnrealResultDocumentV2.model_validate(raw)

    raise ValueError(f"Unsupported Unreal result format version: {version!r}")


def write_result_document(
    document: UnrealResultDocument | UnrealResultDocumentV2,
    path: str | Path,
    *,
    overwrite: bool = False,
) -> Path:
    """Write a validated result document atomically."""

    destination = Path(path).expanduser().resolve()
    destination.parent.mkdir(parents=True, exist_ok=True)

    content = (
        json.dumps(
            document.model_dump(mode="json"),
            indent=2,
            ensure_ascii=False,
            allow_nan=False,
        )
        + "\n"
    )

    if not overwrite:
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
                file.write(content)
                file.flush()
                os.fsync(file.fileno())

        except Exception:
            destination.unlink(missing_ok=True)
            raise

        return destination

    temporary: Path | None = None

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
            temporary = Path(file.name)
            file.write(content)
            file.flush()
            os.fsync(file.fileno())

        temporary.replace(destination)

    except Exception:
        if temporary is not None:
            temporary.unlink(missing_ok=True)

        raise

    return destination
