"""Tests for Unreal result format version 2.0.0."""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

import pytest

from worldengine.integrations.unreal.exchange import (
    create_exchange_document,
)
from worldengine.integrations.unreal.result import (
    UnrealResultDocumentV2,
    create_result_document_v2,
    load_result_document,
    validate_result_against_exchange,
    write_result_document,
)

GENERATION_ID = "11111111-1111-4111-8111-111111111111"

BRIDGE_ID_A = "22222222-2222-4222-8222-222222222222"
BRIDGE_ID_B = "33333333-3333-4333-8333-333333333333"
BRIDGE_ID_C = "44444444-4444-4444-8444-444444444444"

COMPONENT_ID = "55555555-5555-4555-8555-555555555555"


def _project(tmp_path: Path) -> tuple[Path, Path]:
    root = tmp_path / "project"
    blueprints = root / "blueprints"
    blueprints.mkdir(parents=True)

    (root / "wce-project.yaml").write_text(
        """\
schema_version: "1.0"
project:
  id: "11111111-1111-4111-8111-111111111111"
  name: "Result Test"
  description: ""
  created_at: "2026-01-01T00:00:00+00:00"
  updated_at: "2026-01-01T00:00:00+00:00"
blueprints:
  directory: blueprints
assets:
  storage_mode: project
  directory: assets

""",
        encoding="utf-8",
    )

    blueprint = blueprints / "world.yaml"

    blueprint.write_text(
        """\
schema_version: "1.0"
id: test-world
name: Test World
regions:
  - id: north
    name: Northern Reach
    biome: forest
  - id: south
    name: Southern Reach
    biome: grassland

""",
        encoding="utf-8",
    )

    return root, blueprint


def _vector(
    x: float,
    y: float,
    z: float,
) -> dict:
    return {
        "x": x,
        "y": y,
        "z": z,
    }


def _transform(
    x: float = 0.0,
    y: float = 0.0,
    z: float = 0.0,
) -> dict:
    return {
        "location": _vector(x, y, z),
        "rotation": {
            "pitch": 0.0,
            "yaw": 0.0,
            "roll": 0.0,
        },
        "scale": _vector(1.0, 1.0, 1.0),
    }


def _coordinate_system() -> dict:
    return {
        "handedness": "left",
        "up_axis": "Z",
        "length_unit": "centimeters",
        "rotation_unit": "degrees",
        "coordinate_space": "world",
    }


def _provenance(exchange) -> dict:
    return {
        "project_id": exchange.project.id,
        "project_name": exchange.project.name,
        "blueprint_id": exchange.blueprint.id,
        "blueprint_fingerprint": exchange.blueprint.fingerprint,
        "source_export_id": exchange.export_id,
        "source_exchange_format_id": exchange.format_id,
        "source_exchange_format_version": exchange.format_version,
        "unreal_engine_version": "5.9.0",
        "wcebridge_version": "0.2.0",
    }


def _generation(
    generation_id: str = GENERATION_ID,
) -> dict:
    return {
        "generation_id": generation_id,
        "generated_at": datetime(
            2026,
            12,
            18,
            12,
            0,
            tzinfo=UTC,
        ),
        "generation_method": "schematic-region-grid-v1",
        "initial_level_package": "/Game/Maps/Main",
    }


def _baseline() -> dict:
    return {
        "coordinate_system": _coordinate_system(),
        "objects": [
            {
                "object_id": "region:north",
                "object_type": "region",
                "source_blueprint_id": "test-world",
                "source_object_id": "north",
                "intended_transform": _transform(0.0, 0.0, 0.0),
                "intended_dimensions": _vector(
                    100.0,
                    100.0,
                    100.0,
                ),
                "generation_properties": {},
            },
            {
                "object_id": "region:south",
                "object_type": "region",
                "source_blueprint_id": "test-world",
                "source_object_id": "south",
                "intended_transform": _transform(1200.0, 0.0, 0.0),
                "intended_dimensions": _vector(
                    100.0,
                    100.0,
                    100.0,
                ),
                "generation_properties": {},
            },
        ],
    }


def _scene_object(
    *,
    object_id: str,
    source_object_id: str,
    bridge_id: str,
    location_x: float,
    object_path: str,
) -> dict:
    return {
        "object_id": object_id,
        "object_type": "region",
        "identity": {
            "origin": "wce_generated",
            "bridge_id": bridge_id,
            "source_blueprint_id": "test-world",
            "source_object_id": source_object_id,
        },
        "actor_label": f"WCE Region - {source_object_id}",
        "object_path": object_path,
        "transform": _transform(location_x, 0.0, 0.0),
        "bounds": {
            "world_min": _vector(
                location_x - 50.0,
                -50.0,
                -50.0,
            ),
            "world_max": _vector(
                location_x + 50.0,
                50.0,
                50.0,
            ),
            "dimensions": _vector(
                100.0,
                100.0,
                100.0,
            ),
        },
        "components": [],
        "attachments": [],
        "properties": {},
    }


def _snapshot(
    *,
    captured_at: datetime | None = None,
    include_south: bool = True,
) -> dict:
    objects = [
        _scene_object(
            object_id="region:north",
            source_object_id="north",
            bridge_id=BRIDGE_ID_A,
            location_x=0.0,
            object_path=("/Game/Maps/Main.Main:PersistentLevel.North"),
        )
    ]

    if include_south:
        objects.append(
            _scene_object(
                object_id="region:south",
                source_object_id="south",
                bridge_id=BRIDGE_ID_B,
                location_x=1200.0,
                object_path=("/Game/Maps/Main.Main:PersistentLevel.South"),
            )
        )

    return {
        "captured_at": captured_at
        or datetime(
            2026,
            12,
            18,
            13,
            0,
            tzinfo=UTC,
        ),
        "level_package": "/Game/Maps/Main",
        "coordinate_system": _coordinate_system(),
        "objects": objects,
    }


def _result(
    exchange,
    *,
    snapshot: dict | None = None,
) -> UnrealResultDocumentV2:
    return create_result_document_v2(
        provenance=_provenance(exchange),
        generation=_generation(),
        baseline=_baseline(),
        snapshot=snapshot or _snapshot(),
    )


def test_v2_result_round_trip_and_exchange_validation(
    tmp_path: Path,
) -> None:
    root, blueprint = _project(tmp_path)
    exchange = create_exchange_document(root, blueprint)

    result = _result(exchange)

    validate_result_against_exchange(
        result,
        exchange,
    )

    output = tmp_path / "result-v2.json"

    write_result_document(
        result,
        output,
    )

    loaded = load_result_document(output)

    assert loaded == result
    assert loaded.format_version == "2.0.0"


def test_v2_result_identity_is_deterministic(
    tmp_path: Path,
) -> None:
    root, blueprint = _project(tmp_path)
    exchange = create_exchange_document(root, blueprint)

    first = _result(exchange)
    second = _result(exchange)

    assert first.result_id == second.result_id
    assert first.baseline_id == second.baseline_id
    assert first.snapshot_id == second.snapshot_id


def test_v2_capture_timestamp_does_not_change_snapshot_identity(
    tmp_path: Path,
) -> None:
    root, blueprint = _project(tmp_path)
    exchange = create_exchange_document(root, blueprint)

    first = _result(
        exchange,
        snapshot=_snapshot(
            captured_at=datetime(
                2026,
                12,
                18,
                13,
                0,
                tzinfo=UTC,
            )
        ),
    )

    second = _result(
        exchange,
        snapshot=_snapshot(
            captured_at=datetime(
                2026,
                12,
                18,
                14,
                0,
                tzinfo=UTC,
            )
        ),
    )

    assert first.snapshot_id == second.snapshot_id
    assert first.result_id == second.result_id


def test_v2_changed_scene_has_new_snapshot_identity(
    tmp_path: Path,
) -> None:
    root, blueprint = _project(tmp_path)
    exchange = create_exchange_document(root, blueprint)

    first = _result(exchange)

    modified_snapshot = _snapshot()

    modified_snapshot["objects"][0]["transform"]["location"]["x"] = 25.0

    second = _result(
        exchange,
        snapshot=modified_snapshot,
    )

    assert first.generation_id == second.generation_id
    assert first.baseline_id == second.baseline_id
    assert first.snapshot_id != second.snapshot_id
    assert first.result_id != second.result_id


def test_v2_different_generation_has_different_identity(
    tmp_path: Path,
) -> None:
    root, blueprint = _project(tmp_path)
    exchange = create_exchange_document(root, blueprint)

    first = _result(exchange)

    second = create_result_document_v2(
        provenance=_provenance(exchange),
        generation=_generation("66666666-6666-4666-8666-666666666666"),
        baseline=_baseline(),
        snapshot=_snapshot(),
    )

    assert first.baseline_id == second.baseline_id
    assert first.generation_id != second.generation_id
    assert first.result_id != second.result_id


def test_v2_allows_missing_generated_object_in_snapshot(
    tmp_path: Path,
) -> None:
    root, blueprint = _project(tmp_path)
    exchange = create_exchange_document(root, blueprint)

    result = _result(
        exchange,
        snapshot=_snapshot(include_south=False),
    )

    validate_result_against_exchange(
        result,
        exchange,
    )

    assert len(result.generation_baseline.objects) == 2
    assert len(result.scene_snapshot.objects) == 1


def test_v2_rejects_baseline_missing_source_region(
    tmp_path: Path,
) -> None:
    root, blueprint = _project(tmp_path)
    exchange = create_exchange_document(root, blueprint)

    baseline = _baseline()
    baseline["objects"] = baseline["objects"][:1]

    result = create_result_document_v2(
        provenance=_provenance(exchange),
        generation=_generation(),
        baseline=baseline,
        snapshot=_snapshot(),
    )

    with pytest.raises(ValueError, match="baseline regions"):
        validate_result_against_exchange(
            result,
            exchange,
        )


def test_v2_rejects_snapshot_object_not_in_baseline(
    tmp_path: Path,
) -> None:
    root, blueprint = _project(tmp_path)
    exchange = create_exchange_document(root, blueprint)

    snapshot = _snapshot()

    extra = _scene_object(
        object_id="region:unknown",
        source_object_id="unknown",
        bridge_id=BRIDGE_ID_C,
        location_x=2400.0,
        object_path=("/Game/Maps/Main.Main:PersistentLevel.Unknown"),
    )

    snapshot["objects"].append(extra)

    result = create_result_document_v2(
        provenance=_provenance(exchange),
        generation=_generation(),
        baseline=_baseline(),
        snapshot=snapshot,
    )

    with pytest.raises(ValueError, match="generation baseline"):
        validate_result_against_exchange(
            result,
            exchange,
        )


def test_v2_rejects_tampered_result_identity(
    tmp_path: Path,
) -> None:
    root, blueprint = _project(tmp_path)
    exchange = create_exchange_document(root, blueprint)

    payload = _result(exchange).model_dump(mode="json")

    payload["scene_snapshot"]["level_package"] = "/Game/Other"

    with pytest.raises(ValueError, match="identity"):
        UnrealResultDocumentV2.model_validate(payload)


def test_v2_rejects_duplicate_scene_object_ids(
    tmp_path: Path,
) -> None:
    root, blueprint = _project(tmp_path)
    exchange = create_exchange_document(root, blueprint)

    snapshot = _snapshot()
    snapshot["objects"].append(snapshot["objects"][0])

    with pytest.raises(ValueError, match="unique"):
        create_result_document_v2(
            provenance=_provenance(exchange),
            generation=_generation(),
            baseline=_baseline(),
            snapshot=snapshot,
        )


def test_v2_rejects_duplicate_bridge_ids(
    tmp_path: Path,
) -> None:
    root, blueprint = _project(tmp_path)
    exchange = create_exchange_document(root, blueprint)

    snapshot = _snapshot()

    snapshot["objects"][1]["identity"]["bridge_id"] = BRIDGE_ID_A

    with pytest.raises(ValueError, match="Bridge IDs"):
        create_result_document_v2(
            provenance=_provenance(exchange),
            generation=_generation(),
            baseline=_baseline(),
            snapshot=snapshot,
        )


def test_v2_rejects_invalid_bridge_uuid(
    tmp_path: Path,
) -> None:
    root, blueprint = _project(tmp_path)
    exchange = create_exchange_document(root, blueprint)

    snapshot = _snapshot()
    snapshot["objects"][0]["identity"]["bridge_id"] = "not-a-uuid"

    with pytest.raises(ValueError, match="Bridge ID"):
        create_result_document_v2(
            provenance=_provenance(exchange),
            generation=_generation(),
            baseline=_baseline(),
            snapshot=snapshot,
        )


def test_v2_rejects_non_finite_transform_values(
    tmp_path: Path,
) -> None:
    root, blueprint = _project(tmp_path)
    exchange = create_exchange_document(root, blueprint)

    snapshot = _snapshot()
    snapshot["objects"][0]["transform"]["location"]["x"] = float("inf")

    with pytest.raises(ValueError):
        create_result_document_v2(
            provenance=_provenance(exchange),
            generation=_generation(),
            baseline=_baseline(),
            snapshot=snapshot,
        )


def test_v2_rejects_zero_transform_scale(
    tmp_path: Path,
) -> None:
    root, blueprint = _project(tmp_path)
    exchange = create_exchange_document(root, blueprint)

    snapshot = _snapshot()
    snapshot["objects"][0]["transform"]["scale"]["x"] = 0.0

    with pytest.raises(ValueError, match="scale"):
        create_result_document_v2(
            provenance=_provenance(exchange),
            generation=_generation(),
            baseline=_baseline(),
            snapshot=snapshot,
        )


def test_v2_rejects_actor_outside_reported_level(
    tmp_path: Path,
) -> None:
    root, blueprint = _project(tmp_path)
    exchange = create_exchange_document(root, blueprint)

    snapshot = _snapshot()

    snapshot["objects"][0]["object_path"] = "/Game/Other.Other:PersistentLevel.Actor"

    with pytest.raises(ValueError, match="reported level package"):
        create_result_document_v2(
            provenance=_provenance(exchange),
            generation=_generation(),
            baseline=_baseline(),
            snapshot=snapshot,
        )


def test_v2_rejects_attachment_to_unknown_parent(
    tmp_path: Path,
) -> None:
    root, blueprint = _project(tmp_path)
    exchange = create_exchange_document(root, blueprint)

    snapshot = _snapshot()

    snapshot["objects"][0]["attachments"] = [
        {
            "parent_object_id": "unknown-parent",
            "socket_name": None,
        }
    ]

    with pytest.raises(ValueError, match="unknown parent"):
        create_result_document_v2(
            provenance=_provenance(exchange),
            generation=_generation(),
            baseline=_baseline(),
            snapshot=snapshot,
        )


def test_v2_rejects_attachment_to_self(
    tmp_path: Path,
) -> None:
    root, blueprint = _project(tmp_path)
    exchange = create_exchange_document(root, blueprint)

    snapshot = _snapshot()

    snapshot["objects"][0]["attachments"] = [
        {
            "parent_object_id": "region:north",
            "socket_name": None,
        }
    ]

    with pytest.raises(ValueError, match="itself"):
        create_result_document_v2(
            provenance=_provenance(exchange),
            generation=_generation(),
            baseline=_baseline(),
            snapshot=snapshot,
        )


def test_v2_supports_manually_created_objects(
    tmp_path: Path,
) -> None:
    root, blueprint = _project(tmp_path)
    exchange = create_exchange_document(root, blueprint)

    snapshot = _snapshot()

    snapshot["objects"].append(
        {
            "object_id": "unreal:castle",
            "object_type": "building",
            "identity": {
                "origin": "unreal_created",
                "bridge_id": BRIDGE_ID_C,
                "source_blueprint_id": None,
                "source_object_id": None,
            },
            "actor_label": "Castle",
            "object_path": ("/Game/Maps/Main.Main:PersistentLevel.Castle"),
            "transform": _transform(3000.0, 0.0, 0.0),
            "bounds": None,
            "components": [],
            "attachments": [],
            "properties": {},
        }
    )

    result = create_result_document_v2(
        provenance=_provenance(exchange),
        generation=_generation(),
        baseline=_baseline(),
        snapshot=snapshot,
    )

    validate_result_against_exchange(
        result,
        exchange,
    )

    manual = next(
        item for item in result.scene_snapshot.objects if item.object_id == "unreal:castle"
    )

    assert manual.identity.origin == "unreal_created"


def test_v2_supports_component_and_material_references(
    tmp_path: Path,
) -> None:
    root, blueprint = _project(tmp_path)
    exchange = create_exchange_document(root, blueprint)

    snapshot = _snapshot()

    snapshot["objects"][0]["components"] = [
        {
            "component_id": COMPONENT_ID,
            "component_name": "StaticMeshComponent",
            "component_class": "StaticMeshComponent",
            "relative_transform": _transform(),
            "mesh": {
                "object_path": "/Engine/BasicShapes/Cube.Cube",
                "asset_class": "StaticMesh",
                "package_name": "/Engine/BasicShapes/Cube",
                "content_hash": None,
            },
            "materials": [
                {
                    "slot_index": 0,
                    "slot_name": "Element 0",
                    "material": {
                        "object_path": "/Game/Materials/Stone.Stone",
                        "asset_class": "Material",
                        "package_name": "/Game/Materials/Stone",
                        "content_hash": None,
                    },
                }
            ],
            "bounds": None,
            "properties": {},
        }
    ]

    result = create_result_document_v2(
        provenance=_provenance(exchange),
        generation=_generation(),
        baseline=_baseline(),
        snapshot=snapshot,
    )

    assert len(result.scene_snapshot.objects[0].components) == 1

    component = result.scene_snapshot.objects[0].components[0]

    assert component.mesh.object_path == ("/Engine/BasicShapes/Cube.Cube")

    assert component.materials[0].slot_index == 0


def test_v2_rejects_duplicate_component_ids(
    tmp_path: Path,
) -> None:
    root, blueprint = _project(tmp_path)
    exchange = create_exchange_document(root, blueprint)

    snapshot = _snapshot()

    component = {
        "component_id": COMPONENT_ID,
        "component_name": "Mesh",
        "component_class": "StaticMeshComponent",
        "relative_transform": _transform(),
        "mesh": None,
        "materials": [],
        "bounds": None,
        "properties": {},
    }

    snapshot["objects"][0]["components"] = [
        component,
        component,
    ]

    with pytest.raises(ValueError, match="Component IDs"):
        create_result_document_v2(
            provenance=_provenance(exchange),
            generation=_generation(),
            baseline=_baseline(),
            snapshot=snapshot,
        )


def test_v2_rejects_wrong_blueprint_provenance(
    tmp_path: Path,
) -> None:
    root, blueprint = _project(tmp_path)
    exchange = create_exchange_document(root, blueprint)

    provenance = _provenance(exchange)
    provenance["blueprint_id"] = "another-world"

    result = create_result_document_v2(
        provenance=provenance,
        generation=_generation(),
        baseline=_baseline(),
        snapshot=_snapshot(),
    )

    with pytest.raises(ValueError, match="blueprint ID"):
        validate_result_against_exchange(
            result,
            exchange,
        )


def test_v2_registration_compatibility_properties(
    tmp_path: Path,
) -> None:
    root, blueprint = _project(tmp_path)
    exchange = create_exchange_document(root, blueprint)

    result = _result(exchange)

    assert result.project_id == exchange.project.id
    assert result.blueprint_id == exchange.blueprint.id
    assert result.source_export_id == exchange.export_id
    assert result.level_package == "/Game/Maps/Main"
    assert len(result.generated_actors) == 2

    assert result.generation_id == GENERATION_ID
    assert len(result.baseline_id) == 64
    assert len(result.snapshot_id) == 64
