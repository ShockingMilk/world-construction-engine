"""Create and inspect deterministic schematic region blockouts in Unreal Editor."""

from __future__ import annotations

import hashlib
import json
import math
import os
from datetime import UTC, datetime
from pathlib import Path

from .validation import validate_exchange

BRIDGE_VERSION = "0.1.0"
CUBE_MESH = "/Engine/BasicShapes/Cube.Cube"
CUBE_HALF_EXTENT = 50.0
BOUNDS_EPSILON = 1e-6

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


def _vector_xyz(vector) -> tuple[float, float, float]:
    """Convert an Unreal vector into a plain three-dimensional tuple."""
    return (
        float(vector.x),
        float(vector.y),
        float(vector.z),
    )


def _bounds_overlap(
    center_a: tuple[float, float, float],
    extent_a: tuple[float, float, float],
    center_b: tuple[float, float, float],
    extent_b: tuple[float, float, float],
) -> bool:
    """Return whether two axis-aligned bounds overlap with positive volume.

    Face-to-face contact is permitted. An intersection must penetrate by
    more than BOUNDS_EPSILON along all three axes to count as a collision.
    """
    return all(
        abs(center_a[axis] - center_b[axis]) < (extent_a[axis] + extent_b[axis] - BOUNDS_EPSILON)
        for axis in range(3)
    )


def _find_import_collisions(
    existing_actors,
    planned_regions: list[tuple[dict, tuple[float, float, float]]],
) -> list[str]:
    """Find existing collidable actors intersecting proposed region cubes.

    Existing actor bounds are queried using colliding components only.
    Proposed region bounds match the default Unreal basic cube mesh at
    its default scale.

    Actors without an accessible bounds method are ignored, allowing
    non-Actor objects returned by Unreal's subsystem to be skipped.

    Existing actors are never modified.
    """
    existing_bounds = []

    for actor in existing_actors:
        get_bounds = getattr(actor, "get_actor_bounds", None)

        if not callable(get_bounds):
            continue

        try:
            origin, extent = get_bounds(True, False)
            center = _vector_xyz(origin)
            half_extent = _vector_xyz(extent)
        except Exception as error:
            label_getter = getattr(actor, "get_actor_label", None)
            label = label_getter() if callable(label_getter) else "<unknown>"
            raise RuntimeError(
                f"Unable to inspect collision bounds for existing actor '{label}': {error}"
            ) from error

        if any(not math.isfinite(value) for value in center + half_extent):
            raise RuntimeError("Existing actor returned non-finite collision bounds.")

        if any(value < 0 for value in half_extent):
            label_getter = getattr(actor, "get_actor_label", None)
            label = label_getter() if callable(label_getter) else "<unknown>"
            raise RuntimeError(f"Existing actor '{label}' returned invalid collision bounds.")

        if not any(value > 0 for value in half_extent):
            continue

        label_getter = getattr(actor, "get_actor_label", None)
        path_getter = getattr(actor, "get_path_name", None)

        label = label_getter() if callable(label_getter) else "<unknown>"
        object_path = path_getter() if callable(path_getter) else "<path unavailable>"

        existing_bounds.append(
            (
                label,
                object_path,
                center,
                half_extent,
            )
        )

    conflicts = []

    proposed_extent = (
        CUBE_HALF_EXTENT,
        CUBE_HALF_EXTENT,
        CUBE_HALF_EXTENT,
    )

    for region, location in planned_regions:
        for label, object_path, center, extent in existing_bounds:
            if _bounds_overlap(
                location,
                proposed_extent,
                center,
                extent,
            ):
                conflicts.append(
                    f"Region '{region['name']}' ({region['id']}) at "
                    f"{location} overlaps existing actor '{label}' "
                    f"({object_path})."
                )

    return conflicts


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
    """Reject temporary editor worlds when capturing existing actors."""
    if level_package == "/Temp" or level_package.startswith("/Temp/"):
        raise RuntimeError(
            "The active Unreal level is temporary ("
            + level_package
            + "). Open and save the intended persistent level before "
            "capturing WCE actors."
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
        region["id"]: region["name"] for region in exchange["blueprint_document"]["regions"]
    }

    found: dict[str, dict[str, str]] = {}
    object_paths: set[str] = set()
    expected_path_prefix = level_package + "."

    for actor in actors:
        if not _actor_has_export(actor, export_id):
            continue

        actor_fingerprint = _tag_value(actor, FINGERPRINT_TAG)

        if actor_fingerprint != fingerprint:
            raise ValueError("An actor for this export has a mismatched blueprint fingerprint.")

        region_id = _tag_value(actor, REGION_TAG)

        if not region_id:
            raise ValueError("An actor for this export is missing its WCE region ID tag.")

        if region_id not in expected_regions:
            raise ValueError("An actor for this export references an unknown region: " + region_id)

        if region_id in found:
            raise ValueError("Multiple Unreal actors claim WCE region ID: " + region_id)

        actor_label = actor.get_actor_label()
        object_path = actor.get_path_name()

        if not isinstance(actor_label, str) or not actor_label.strip():
            raise ValueError(f"The actor for region {region_id} has no valid label.")

        if not isinstance(object_path, str) or not object_path.startswith(expected_path_prefix):
            raise ValueError(
                f"The actor for region {region_id} does not belong to "
                "the currently active level package."
            )

        if object_path in object_paths:
            raise ValueError("Multiple WCE region actors share an object path: " + object_path)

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
            "The current level is missing WCE actors for these regions: " + ", ".join(missing)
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
            json.dump(
                payload,
                file,
                indent=2,
                ensure_ascii=False,
                allow_nan=False,
            )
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
        "WCEBridge captured " + str(len(generated)) + " existing region actors. "
        "The level was not modified."
    )

    return output


def import_exchange(
    exchange_path: str,
    result_path: str,
    spacing_cm: float = 1200.0,
) -> str:
    """Validate and import an exchange; return the written result path.

    Existing actors are never replaced. Proposed region placement is checked
    against existing collidable geometry before any actor is spawned.

    If actor creation or result writing fails, only actors created by this
    invocation are destroyed.
    """
    import unreal

    source = Path(exchange_path).expanduser().resolve()
    destination = Path(result_path).expanduser().resolve()

    if not math.isfinite(spacing_cm) or spacing_cm <= 0:
        raise ValueError("Region spacing must be a finite positive value.")

    if destination.exists():
        raise FileExistsError("Result manifest already exists; choose a new path.")

    exchange = _load_exchange(source)

    subsystem, _world, level_package = _get_editor_context(unreal)

    existing = subsystem.get_all_level_actors()

    if any(_actor_has_export(actor, exchange["export_id"]) for actor in existing):
        raise ValueError("This export has already been imported into the current level.")

    regions = sorted(
        exchange["blueprint_document"]["regions"],
        key=lambda item: item["id"],
    )

    columns = max(1, int(len(regions) ** 0.5))

    planned_regions = []

    for index, region in enumerate(regions):
        row, column = divmod(index, columns)

        location = (
            column * spacing_cm,
            row * spacing_cm,
            0.0,
        )

        planned_regions.append((region, location))

    # Preflight every proposed region before spawning any actors.
    conflicts = _find_import_collisions(
        existing,
        planned_regions,
    )

    if conflicts:
        details = "\n".join("  - " + conflict for conflict in conflicts)

        raise ValueError(
            "WCEBridge import blocked: existing geometry conflicts "
            "with proposed region placement.\n"
            + details
            + "\nNo actors were created and no result manifest was written."
        )

    mesh = unreal.EditorAssetLibrary.load_asset(CUBE_MESH)

    if mesh is None:
        raise RuntimeError("Unable to load Unreal basic cube mesh: " + CUBE_MESH)

    created = []

    try:
        for region, coordinates in planned_regions:
            location = unreal.Vector(*coordinates)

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
                raise RuntimeError("Spawned actor has no StaticMeshComponent: " + region["id"])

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

        output = _write_result_payload(
            payload,
            destination,
        )

        unreal.log(
            "WCEBridge generated " + str(len(generated)) + " schematic region actors. "
            "Save the Unreal level to persist the blockout."
        )

        return output

    except Exception as operation_error:
        rollback_failures = []

        for actor in reversed(created):
            try:
                destroyed = subsystem.destroy_actor(actor)

                if destroyed is False:
                    raise RuntimeError("Unreal reported that actor destruction failed.")

            except Exception as rollback_error:
                try:
                    actor_identity = actor.get_path_name()
                except Exception:
                    actor_identity = "<actor path unavailable>"

                rollback_failures.append(f"{actor_identity}: {rollback_error}")

        if rollback_failures:
            details = "; ".join(rollback_failures)

            message = (
                f"WCEBridge import failed: {operation_error}. "
                "Rollback was incomplete; one or more newly created actors "
                "could not be removed: "
                f"{details}"
            )

            unreal.log_error(message)

            raise RuntimeError(message) from operation_error

        raise
