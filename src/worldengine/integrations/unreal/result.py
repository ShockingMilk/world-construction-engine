"""Validated Unreal-to-WCE generation result manifests."""

from __future__ import annotations

import json
import os
import tempfile
from datetime import UTC, datetime
from hashlib import sha256
from pathlib import Path, PurePosixPath
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from worldengine.integrations.unreal.exchange import UnrealExchangeDocument

RESULT_FORMAT_ID = "wce.unreal.result"
RESULT_FORMAT_VERSION = "1.0.0"
BRIDGE_VERSION = "0.1.0"


def _canonical_json(value: Any) -> str:
    return json.dumps(
        value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False
    )


def calculate_result_id(payload: dict[str, Any]) -> str:
    return sha256(_canonical_json(payload).encode("utf-8")).hexdigest()


class StrictResultModel(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class GeneratedRegionActor(StrictResultModel):
    region_id: str = Field(min_length=1)
    region_name: str = Field(min_length=1)
    actor_label: str = Field(min_length=1)
    object_path: str = Field(min_length=1)

    @model_validator(mode="after")
    def validate_object_path(self) -> GeneratedRegionActor:
        if not self.object_path.startswith("/") or "." not in self.object_path:
            raise ValueError("Generated actor object path must be an absolute Unreal object path.")
        if ".." in PurePosixPath(self.object_path).parts:
            raise ValueError("Generated actor object path cannot contain traversal segments.")
        return self


class UnrealResultDocument(StrictResultModel):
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
        if (
            not self.level_package.startswith("/")
            or ".." in PurePosixPath(self.level_package).parts
        ):
            raise ValueError("Level package must be an absolute Unreal package path.")
        expected_actor_prefix = self.level_package + "."
        if any(not path.startswith(expected_actor_prefix) for path in paths):
            raise ValueError(
                "Generated actor object paths must match the reported level package identity."
            )
        if self.result_id != calculate_result_id(
            self.model_dump(mode="json", exclude={"result_id", "generated_at"})
        ):
            raise ValueError("Result identity does not match the result contents.")
        return self


def create_result_document(
    *,
    exchange: UnrealExchangeDocument,
    unreal_engine_version: str,
    level_package: str,
    generated_actors: list[dict[str, str]],
    generated_at: str | None = None,
) -> UnrealResultDocument:
    """Create a deterministic result identity for a completed Unreal import."""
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


def validate_result_against_exchange(
    result: UnrealResultDocument,
    exchange: UnrealExchangeDocument,
) -> None:
    """Require exact project, revision, export, and region correspondence."""
    checks = (
        (result.project_id, exchange.project.id, "project ID"),
        (result.blueprint_id, exchange.blueprint.id, "blueprint ID"),
        (result.blueprint_fingerprint, exchange.blueprint.fingerprint, "blueprint fingerprint"),
        (result.source_export_id, exchange.export_id, "source export ID"),
        (result.spatial_layout, exchange.spatial.preview_layout, "spatial layout"),
    )
    for actual, expected, label in checks:
        if actual != expected:
            raise ValueError(f"Unreal result {label} does not match the exchange document.")

    expected_regions = {
        region["id"]: region["name"] for region in exchange.blueprint_document.get("regions", [])
    }
    actual_regions = {actor.region_id: actor.region_name for actor in result.generated_actors}
    if actual_regions != expected_regions:
        raise ValueError("Unreal result regions do not exactly match the source blueprint.")


def load_result_document(path: str | Path) -> UnrealResultDocument:
    source = Path(path)
    with source.open("r", encoding="utf-8") as file:
        raw = json.load(file)
    if not isinstance(raw, dict):
        raise ValueError("Unreal result document root must be a JSON object.")
    return UnrealResultDocument.model_validate(raw)


def write_result_document(
    document: UnrealResultDocument,
    path: str | Path,
    *,
    overwrite: bool = False,
) -> Path:
    destination = Path(path).expanduser().resolve()
    destination.parent.mkdir(parents=True, exist_ok=True)
    content = json.dumps(document.model_dump(mode="json"), indent=2, ensure_ascii=False) + "\n"
    if not overwrite:
        descriptor = os.open(destination, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        try:
            with os.fdopen(descriptor, "w", encoding="utf-8", newline="\n") as file:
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
