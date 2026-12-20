"""Create and inspect deterministic schematic region blockouts in Unreal Editor."""

from __future__ import annotations

import hashlib
import json
import os
from datetime import UTC, datetime
from pathlib import Path

from .validation import validate_exchange


BRIDGE_VERSION = "0.1.0"
CUBE_MESH = "/Engine/BasicShapes/Cube.Cube"

EXPORT_TAG = "WCE_EXPORT_ID="
FINGERPRINT_TAG = "WCE_BLUEPRINT_FINGERPRINT="
REGION_TAG = "WCE_REGION_ID="


def _actor_tags(actor) -> tuple[str, ...]:
    """Read actor tags using Unreal's editor-property API.

    Unreal's actor subsystem can return non-Actor objects as well. Objects
    without an accessible tags property are ignored by returning an empty
    tuple.
    """
    try:
        values = actor.get_editor_property("tags")
    except Exception:
        return ()

    if values is None:
        return ()

    return tuple(str(tag) for tag in values)


def _set_actor_tags(actor, tags: list[str]) -> None:
    """Set actor tags using Unreal's editor-property API."""
    actor.set_editor_property("tags", tags)


def _tag_value(actor, prefix: str) -> str | None:
    """Return the value of the first matching Unreal actor tag."""
    for value in _actor_tags(actor):
        if value.startswith(prefix):
            return value[len(prefix) :]
    return None


def _actor_has_export(actor, export_id: str) -> bool:
    return _tag_value(actor, EXPORT_TAG) == export_id


def _load_exchange(exchange_path: str | Path) -> dict:
    source = Path(exchange_path).expanduser().resolve()
    with source.open("r", encoding="utf-8") as file:
        raw = json.load(file)
    return validate_exchange(raw)


def _get_editor_context(unreal):
    """Return the actor subsystem and current editor world."""
    actor_subsystem = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    if actor_subsystem is None:
        raise RuntimeError("Unreal Editor Actor Subsystem is unavailable.")

    editor_subsystem = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem)
    if editor_subsystem is None:
        raise RuntimeError("Unreal Editor Subsystem is unavailable.")

    world = editor_subsystem.get_editor_world()
    if world is None:
        raise RuntimeError("No active Unreal Editor world is available.")

    package = world.get_outermost()
    if package is None:
        raise RuntimeError("The active Unreal Editor world has no outermost package.")

    level_package = package.get_name()
    if not isinstance(level_package, str) or not level_package.startswith("/"):
        raise RuntimeError("The active Unreal level has an invalid package identity.")

    return actor_subsystem, world, level_package


def _require_persistent_level(level_package: str) -> None:
    """Reject temporary editor worlds for operations that use the active level."""
    if level_package == "/Temp" or level_package.startswith("/Temp/"):
        raise RuntimeError(
            "The active Unreal level is temporary ("
            + level_package
            + "). Open and save the intended persistent level before running "
            "a WCEBridge operation."
        )


def _collect_generated_actors(
    actors,
    exchange: dict,
    level_package: str,
) -> list[dict[str, str]]:
    """Validate and describe actors belonging to one exchange export.

    This function is read-only. It never changes actors or the current level.
    Non-Actor objects returned by Unreal's actor subsystem are ignored.
    """
    export_id = exchange["export_id"]
    fingerprint = exchange["blueprint"]["fingerprint"]
    expected_regions = {
        region["id"]: region["name"]
        for region in exchange["blueprint_document"]["regions"]
    }

    found: dict[str, dict[str, str]] = {}
    object_paths: set[str] = set()
    expected_path_prefix = level_package + "."

    for actor in actors:
        if not _actor_has_export(actor, export_id):
            continue

        actor_fingerprint = _tag_value(actor, FINGERPRINT_TAG)
        if actor_fingerprint != fingerprint:
            raise ValueError(
                "An actor for this export has a mismatched blueprint fingerprint."
            )

        region_id = _tag_value(actor, REGION_TAG)
        if not region_id:
            raise ValueError("An actor for this export is missing its WCE region ID tag.")
        if region_id not in expected_regions:
            raise ValueError(
                f"An actor for this export references an unknown region: {region_id}"
            )
        if region_id in found:
            raise ValueError(f"Multiple Unreal actors claim WCE region ID: {region_id}")

        actor_label = actor.get_actor_label()
        object_path = actor.get_path_name()

        if not isinstance(actor_label, str) or not actor_label.strip():
            raise ValueError(f"The actor for region {region_id} has no valid label.")
        if not isinstance(object_path, str) or not object_path.startswith(
            expected_path_prefix
        ):
            raise ValueError(
                f"The actor for region {region_id} does not belong to "
                "the currently active level package."
            )
        if object_path in object_paths:
            raise ValueError(
                f"Multiple WCE region actors share an object path: {object_path}"
            )

        object_paths.add(object_path)
        found[region_id] = {
            "region_id": region_id,
            "region_name": expected_regions[region_id],
            "actor_label": actor_label,
            "object_path": object_path,
        }

    missing = sorted(set(expected_regions) - set(found))
    if missing:
        raise ValueError(
            "The current level is missing WCE actors for these regions: "
            + ", ".join(missing)
        )

    return [found[region_id] for region_id in sorted(found)]


def _create_result_payload(
    exchange: dict,
    level_package: str,
    generated_actors: list[dict[str, str]],
    unreal_engine_version: str,
) -> dict:
    """Create a result manifest using the WCE result identity contract."""
    payload = {
        "format_id": "wce.unreal.result",
        "format_version": "1.0.0",
        "project_id": exchange["project"]["id"],
        "project_name": exchange["project"]["name"],
        "blueprint_id": exchange["blueprint"]["id"],
        "blueprint_fingerprint": exchange["blueprint"]["fingerprint"],
        "source_export_id": exchange["export_id"],
        "source_exchange_format_id": exchange["format_id"],
        "source_exchange_format_version": exchange["format_version"],
        "unreal_engine_version": unreal_engine_version,
        "wcebridge_version": BRIDGE_VERSION,
        "spatial_layout": exchange["spatial"]["preview_layout"],
        "level_package": level_package,
        "generated_actors": generated_actors,
    }

    canonical = json.dumps(
        payload,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    )
    payload["result_id"] = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
    payload["generated_at"] = datetime.now(UTC).isoformat()
    return payload


def _write_result_payload(payload: dict, destination: Path) -> str:
    """Write a result manifest without ever replacing an existing file."""
    destination.parent.mkdir(parents=True, exist_ok=True)
    descriptor = os.open(
        destination,
        os.O_WRONLY | os.O_CREAT | os.O_EXCL,
        0o600,
    )

    try:
        output_file = os.fdopen(
            descriptor,
            "w",
            encoding="utf-8",
            newline="\n",
        )
        descriptor = -1

        with output_file as file:
            json.dump(payload, file, indent=2, ensure_ascii=False, allow_nan=False)
            file.write("\n")
            file.flush()
            os.fsync(file.fileno())
    except Exception:
        if descriptor >= 0:
            os.close(descriptor)
        destination.unlink(missing_ok=True)
        raise

    return str(destination)


def capture_result_from_existing_actors(
    exchange_path: str,
    result_path: str,
) -> str:
    """Create a result manifest from actors already present in the active level.

    This operation is read-only with respect to Unreal actors and the level.
    It does not spawn, delete, move, rename, or modify actors.
    """
    import unreal

    source = Path(exchange_path).expanduser().resolve()
    destination = Path(result_path).expanduser().resolve()

    if destination.exists():
        raise FileExistsError("Result manifest already exists; choose a new path.")

    exchange = _load_exchange(source)
    subsystem, _world, level_package = _get_editor_context(unreal)
    _require_persistent_level(level_package)

    generated = _collect_generated_actors(
        subsystem.get_all_level_actors(),
        exchange,
        level_package,
    )
    payload = _create_result_payload(
        exchange,
        level_package,
        generated,
        str(unreal.SystemLibrary.get_engine_version()),
    )
    output = _write_result_payload(payload, destination)

    unreal.log(
        "WCEBridge captured "
        + str(len(generated))
        + " existing region actors. The level was not modified."
    )
    return output


def import_exchange(
    exchange_path: str,
    result_path: str,
    spacing_cm: float = 1200.0,
) -> str:
    """Validate and import an exchange; return the written result path.

    Existing actors are never replaced. If actor creation or result writing
    fails, only actors created by this invocation are destroyed.
    """
    import unreal

    source = Path(exchange_path).expanduser().resolve()
    destination = Path(result_path).expanduser().resolve()

    if not spacing_cm > 0:
        raise ValueError("Region spacing must be positive.")
    if destination.exists():
        raise FileExistsError("Result manifest already exists; choose a new path.")

    exchange = _load_exchange(source)
    subsystem, _world, level_package = _get_editor_context(unreal)
    _require_persistent_level(level_package)

    existing = subsystem.get_all_level_actors()
    if any(_actor_has_export(actor, exchange["export_id"]) for actor in existing):
        raise ValueError("This export has already been imported into the current level.")

    mesh = unreal.EditorAssetLibrary.load_asset(CUBE_MESH)
    if mesh is None:
        raise RuntimeError(f"Unable to load Unreal basic cube mesh: {CUBE_MESH}")

    regions = sorted(
        exchange["blueprint_document"]["regions"],
        key=lambda item: item["id"],
    )
    columns = max(1, int(len(regions) ** 0.5))
    created = []

    try:
        for index, region in enumerate(regions):
            row, column = divmod(index, columns)
            location = unreal.Vector(
                column * spacing_cm,
                row * spacing_cm,
                0.0,
            )
            actor = subsystem.spawn_actor_from_class(
                unreal.StaticMeshActor,
                location,
                unreal.Rotator(),
            )
            if actor is None:
                raise RuntimeError(
                    f"Unreal failed to spawn region actor: {region['id']}"
                )
            created.append(actor)

            component = actor.get_component_by_class(unreal.StaticMeshComponent)
            if component is None:
                raise RuntimeError(
                    f"Spawned actor has no StaticMeshComponent: {region['id']}"
                )

            component.set_static_mesh(mesh)
            actor.set_actor_label(
                "WCE Region - " + region["name"],
                mark_dirty=True,
            )
            actor.set_folder_path("WCEBridge/" + exchange["blueprint"]["id"])

            updated_tags = list(_actor_tags(actor)) + [
                EXPORT_TAG + exchange["export_id"],
                FINGERPRINT_TAG + exchange["blueprint"]["fingerprint"],
                REGION_TAG + region["id"],
            ]
            _set_actor_tags(actor, updated_tags)

        generated = _collect_generated_actors(
            subsystem.get_all_level_actors(),
            exchange,
            level_package,
        )
        payload = _create_result_payload(
            exchange,
            level_package,
            generated,
            str(unreal.SystemLibrary.get_engine_version()),
        )
        output = _write_result_payload(payload, destination)

        unreal.log(
            "WCEBridge generated "
            + str(len(generated))
            + " schematic region actors. Save the Unreal level to persist the blockout."
        )
        return output

    except Exception as operation_error:
        rollback_failures = []

        for actor in reversed(created):
            try:
                subsystem.destroy_actor(actor)
            except Exception as rollback_error:
                try:
                    actor_identity = actor.get_path_name()
                except Exception:
                    actor_identity = "<actor path unavailable>"
                rollback_failures.append(
                    f"{actor_identity}: {rollback_error}"
                )

        if rollback_failures:
            details = "; ".join(rollback_failures)
            message = (
                f"WCEBridge import failed: {operation_error}. "
                "Rollback was incomplete; one or more newly created actors "
                f"could not be removed: {details}"
            )
            unreal.log_error(message)
            raise RuntimeError(message) from operation_error

        raise
