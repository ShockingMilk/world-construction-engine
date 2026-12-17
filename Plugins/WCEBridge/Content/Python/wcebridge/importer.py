"""Create a deterministic schematic region blockout in Unreal Editor."""

from __future__ import annotations

import json
import os
from datetime import UTC
from pathlib import Path

from .validation import validate_exchange

BRIDGE_VERSION = "0.1.0"
CUBE_MESH = "/Engine/BasicShapes/Cube.Cube"


def _tag_value(actor, prefix: str) -> str | None:
    for tag in actor.tags:
        value = str(tag)
        if value.startswith(prefix):
            return value[len(prefix) :]
    return None


def _actor_has_export(actor, export_id: str) -> bool:
    return _tag_value(actor, "WCE_EXPORT_ID=") == export_id


def import_exchange(exchange_path: str, result_path: str, spacing_cm: float = 1200.0) -> str:
    """Validate and import an exchange; return the written result path.

    Existing actors are never replaced. If any actor creation fails, only actors
    created by this invocation are destroyed.
    """
    import unreal

    source = Path(exchange_path).expanduser().resolve()
    destination = Path(result_path).expanduser().resolve()
    with source.open("r", encoding="utf-8") as file:
        exchange = validate_exchange(json.load(file))
    if not spacing_cm > 0:
        raise ValueError("Region spacing must be positive.")
    if destination.exists():
        raise FileExistsError("Result manifest already exists; choose a new path.")

    subsystem = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    if subsystem is None:
        raise RuntimeError("Unreal Editor Actor Subsystem is unavailable.")
    existing = subsystem.get_all_level_actors()
    if any(_actor_has_export(actor, exchange["export_id"]) for actor in existing):
        raise ValueError("This export has already been imported into the current level.")

    mesh = unreal.EditorAssetLibrary.load_asset(CUBE_MESH)
    if mesh is None:
        raise RuntimeError(f"Unable to load Unreal basic cube mesh: {CUBE_MESH}")

    regions = sorted(exchange["blueprint_document"]["regions"], key=lambda item: item["id"])
    columns = max(1, int(len(regions) ** 0.5))
    created = []
    generated = []
    try:
        for index, region in enumerate(regions):
            row, column = divmod(index, columns)
            location = unreal.Vector(column * spacing_cm, row * spacing_cm, 0.0)
            actor = subsystem.spawn_actor_from_class(
                unreal.StaticMeshActor,
                location,
                unreal.Rotator(),
            )
            if actor is None:
                raise RuntimeError(f"Unreal failed to spawn region actor: {region['id']}")
            created.append(actor)
            component = actor.get_component_by_class(unreal.StaticMeshComponent)
            if component is None:
                raise RuntimeError(f"Spawned actor has no StaticMeshComponent: {region['id']}")
            component.set_static_mesh(mesh)
            actor.set_actor_label("WCE Region - " + region["name"], mark_dirty=True)
            actor.set_folder_path("WCEBridge/" + exchange["blueprint"]["id"])
            actor.tags = list(actor.tags) + [
                "WCE_EXPORT_ID=" + exchange["export_id"],
                "WCE_BLUEPRINT_FINGERPRINT=" + exchange["blueprint"]["fingerprint"],
                "WCE_REGION_ID=" + region["id"],
            ]
            generated.append(
                {
                    "region_id": region["id"],
                    "region_name": region["name"],
                    "actor_label": actor.get_actor_label(),
                    "object_path": actor.get_path_name(),
                }
            )

        world = unreal.EditorLevelLibrary.get_editor_world()
        if world is None:
            raise RuntimeError("No active Unreal Editor world is available.")
        level_package = world.get_outermost().get_name()
        result = {
            "format_id": "wce.unreal.result",
            "format_version": "1.0.0",
            "project_id": exchange["project"]["id"],
            "project_name": exchange["project"]["name"],
            "blueprint_id": exchange["blueprint"]["id"],
            "blueprint_fingerprint": exchange["blueprint"]["fingerprint"],
            "source_export_id": exchange["export_id"],
            "source_exchange_format_id": exchange["format_id"],
            "source_exchange_format_version": exchange["format_version"],
            "unreal_engine_version": str(unreal.SystemLibrary.get_engine_version()),
            "wcebridge_version": BRIDGE_VERSION,
            "spatial_layout": "schematic-region-grid-v1",
            "level_package": level_package,
            "generated_actors": generated,
        }
        # The WCE result ID excludes generated_at and result_id.
        import hashlib

        identity = json.dumps(
            result,
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
            allow_nan=False,
        )
        result["result_id"] = hashlib.sha256(identity.encode("utf-8")).hexdigest()
        from datetime import datetime

        result["generated_at"] = datetime.now(UTC).isoformat()
        destination.parent.mkdir(parents=True, exist_ok=True)
        descriptor = os.open(destination, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        try:
            with os.fdopen(descriptor, "w", encoding="utf-8", newline="\n") as file:
                json.dump(result, file, indent=2, ensure_ascii=False, allow_nan=False)
                file.write("\n")
                file.flush()
                os.fsync(file.fileno())
        except Exception:
            destination.unlink(missing_ok=True)
            raise
        unreal.log("WCEBridge generated a schematic blockout. Save the Unreal level to persist it.")
        return str(destination)
    except Exception:
        for actor in reversed(created):
            try:
                subsystem.destroy_actor(actor)
            except Exception as rollback_error:
                unreal.log_error(
                    "WCEBridge rollback could not destroy an actor: " + str(rollback_error)
                )
        raise
