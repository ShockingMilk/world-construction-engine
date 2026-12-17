"""Tests for Unreal generation result manifests."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from worldengine.integrations.unreal.exchange import create_exchange_document
from worldengine.integrations.unreal.result import (
    UnrealResultDocument,
    create_result_document,
    load_result_document,
    validate_result_against_exchange,
    write_result_document,
)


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


def _result(exchange):
    return create_result_document(
        exchange=exchange,
        unreal_engine_version="5.9.0",
        level_package="/Game/Maps/Main",
        generated_actors=[
            {
                "region_id": "north",
                "region_name": "Northern Reach",
                "actor_label": "WCE Region - Northern Reach",
                "object_path": "/Game/Maps/Main.Main:PersistentLevel.StaticMeshActor_0",
            },
            {
                "region_id": "south",
                "region_name": "Southern Reach",
                "actor_label": "WCE Region - Southern Reach",
                "object_path": "/Game/Maps/Main.Main:PersistentLevel.StaticMeshActor_1",
            },
        ],
        generated_at="2026-12-17T00:00:00+00:00",
    )


def test_result_round_trip_and_exchange_validation(tmp_path: Path) -> None:
    root, blueprint = _project(tmp_path)
    exchange = create_exchange_document(root, blueprint)
    result = _result(exchange)
    validate_result_against_exchange(result, exchange)
    output = tmp_path / "result.json"
    write_result_document(result, output)
    assert load_result_document(output) == result


def test_result_identity_is_deterministic(tmp_path: Path) -> None:
    root, blueprint = _project(tmp_path)
    exchange = create_exchange_document(root, blueprint)
    assert _result(exchange).result_id == _result(exchange).result_id


def test_result_rejects_duplicate_region_actors(tmp_path: Path) -> None:
    root, blueprint = _project(tmp_path)
    exchange = create_exchange_document(root, blueprint)
    payload = _result(exchange).model_dump(mode="json")
    payload["generated_actors"].append(payload["generated_actors"][0])
    with pytest.raises(ValueError, match="unique"):
        UnrealResultDocument.model_validate(payload)


def test_result_rejects_tampered_identity(tmp_path: Path) -> None:
    root, blueprint = _project(tmp_path)
    exchange = create_exchange_document(root, blueprint)
    payload = _result(exchange).model_dump(mode="json")
    payload["level_package"] = "/Game/Other/Map"
    with pytest.raises(ValueError, match="identity"):
        UnrealResultDocument.model_validate(payload)


def test_result_rejects_mismatched_export(tmp_path: Path) -> None:
    root, blueprint = _project(tmp_path)
    exchange = create_exchange_document(root, blueprint)
    result = _result(exchange)
    payload = result.model_dump(mode="json")
    payload["source_export_id"] = "0" * 64
    from worldengine.integrations.unreal.result import calculate_result_id

    identity = {
        key: value for key, value in payload.items() if key not in {"result_id", "generated_at"}
    }
    payload["result_id"] = calculate_result_id(identity)
    altered = UnrealResultDocument.model_validate(payload)
    with pytest.raises(ValueError, match="export ID"):
        validate_result_against_exchange(altered, exchange)


def test_result_rejects_wrong_region_set(tmp_path: Path) -> None:
    root, blueprint = _project(tmp_path)
    exchange = create_exchange_document(root, blueprint)
    result = _result(exchange)
    payload = result.model_dump(mode="json")
    payload["generated_actors"] = payload["generated_actors"][:1]
    from worldengine.integrations.unreal.result import calculate_result_id

    identity = {
        key: value for key, value in payload.items() if key not in {"result_id", "generated_at"}
    }
    payload["result_id"] = calculate_result_id(identity)
    altered = UnrealResultDocument.model_validate(payload)
    with pytest.raises(ValueError, match="regions"):
        validate_result_against_exchange(altered, exchange)


def test_result_file_does_not_overwrite(tmp_path: Path) -> None:
    root, blueprint = _project(tmp_path)
    result = _result(create_exchange_document(root, blueprint))
    output = tmp_path / "result.json"
    write_result_document(result, output)
    with pytest.raises(FileExistsError):
        write_result_document(result, output)


def test_result_rejects_non_object_json(tmp_path: Path) -> None:
    path = tmp_path / "bad.json"
    path.write_text(json.dumps([]), encoding="utf-8")
    with pytest.raises(ValueError, match="JSON object"):
        load_result_document(path)


def test_result_rejects_actor_outside_reported_level(tmp_path: Path) -> None:
    root, blueprint = _project(tmp_path)
    exchange = create_exchange_document(root, blueprint)
    payload = _result(exchange).model_dump(mode="json")
    payload["generated_actors"][0]["object_path"] = "/Game/Other.Other:PersistentLevel.Actor"
    from worldengine.integrations.unreal.result import calculate_result_id

    identity = {
        key: value for key, value in payload.items() if key not in {"result_id", "generated_at"}
    }
    payload["result_id"] = calculate_result_id(identity)
    with pytest.raises(ValueError, match="reported level package"):
        UnrealResultDocument.model_validate(payload)
