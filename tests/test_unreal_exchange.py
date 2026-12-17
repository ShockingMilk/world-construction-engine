"""Tests for the WCE-to-Unreal exchange contract."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from worldengine.integrations.unreal.exchange import (
    create_exchange_document,
    load_exchange_document,
    write_exchange_document,
)


def _project(tmp_path: Path) -> tuple[Path, Path]:
    root = tmp_path / "project"
    blueprints = root / "blueprints"
    blueprints.mkdir(parents=True)

    (root / "wce-project.yaml").write_text(
        """
schema_version: "1.0"
project:
  id: "11111111-1111-4111-8111-111111111111"
  name: "Exchange Test"
  description: "Test project"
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

    blueprint = blueprints / "test-world.yaml"
    blueprint.write_text(
        """
schema_version: "1.0"
id: test-world
name: Test World
description: Exchange test world
units: metric
regions:
  - id: northern-region
    name: Northern Region
    biome: forest
    elevation_min_m: 100
    elevation_max_m: 900
  - id: southern-region
    name: Southern Region
    biome: grassland
    elevation_min_m: 50
    elevation_max_m: 500
rules:
  gravity_m_s2: 9.81
""",
        encoding="utf-8",
    )

    return root, blueprint


def test_exchange_document_is_valid_and_self_describing(tmp_path: Path) -> None:
    root, blueprint = _project(tmp_path)

    document = create_exchange_document(root, blueprint)

    assert document.format_id == "wce.unreal.exchange"
    assert document.format_version == "1.0.0"
    assert document.blueprint.id == "test-world"
    assert document.construction_plan.project_id == document.project.id
    assert document.spatial.preview_is_authoritative_geography is False
    assert document.spatial.preview_layout == "schematic-region-grid-v1"


def test_export_identity_is_deterministic(tmp_path: Path) -> None:
    root, blueprint = _project(tmp_path)

    first = create_exchange_document(root, blueprint)
    second = create_exchange_document(root, blueprint)

    assert first.export_id == second.export_id
    assert first.blueprint.fingerprint == second.blueprint.fingerprint


def test_export_rejects_blueprint_outside_project(tmp_path: Path) -> None:
    root, _ = _project(tmp_path)
    outside = tmp_path / "outside.yaml"
    outside.write_text("id: outside", encoding="utf-8")

    with pytest.raises(ValueError, match="inside the selected WCE project"):
        create_exchange_document(root, outside)


def test_exchange_round_trip(tmp_path: Path) -> None:
    root, blueprint = _project(tmp_path)
    document = create_exchange_document(root, blueprint)
    output = tmp_path / "exchange.json"

    write_exchange_document(document, output)
    loaded = load_exchange_document(output)

    assert loaded == document


def test_exchange_write_does_not_overwrite_by_default(tmp_path: Path) -> None:
    root, blueprint = _project(tmp_path)
    document = create_exchange_document(root, blueprint)
    output = tmp_path / "exchange.json"

    write_exchange_document(document, output)

    with pytest.raises(FileExistsError):
        write_exchange_document(document, output)


def test_exchange_rejects_tampered_blueprint(tmp_path: Path) -> None:
    root, blueprint = _project(tmp_path)
    document = create_exchange_document(root, blueprint)

    payload = document.model_dump(mode="json")
    payload["blueprint_document"]["name"] = "Tampered World"

    from worldengine.integrations.unreal.exchange import UnrealExchangeDocument

    with pytest.raises(ValueError, match="fingerprint"):
        UnrealExchangeDocument.model_validate(payload)


def test_exchange_rejects_unsupported_version(tmp_path: Path) -> None:
    root, blueprint = _project(tmp_path)
    document = create_exchange_document(root, blueprint)
    payload = document.model_dump(mode="json")
    payload["format_version"] = "2.0.0"

    from worldengine.integrations.unreal.exchange import UnrealExchangeDocument

    with pytest.raises(ValueError):
        UnrealExchangeDocument.model_validate(payload)


def test_exchange_rejects_unsafe_source_path(tmp_path: Path) -> None:
    root, blueprint = _project(tmp_path)
    document = create_exchange_document(root, blueprint)
    payload = document.model_dump(mode="json")
    payload["blueprint"]["source_path"] = "../outside.yaml"

    from worldengine.integrations.unreal.exchange import UnrealExchangeDocument

    with pytest.raises(ValueError, match="safe project-relative"):
        UnrealExchangeDocument.model_validate(payload)


def test_exchange_rejects_modified_plan(tmp_path: Path) -> None:
    root, blueprint = _project(tmp_path)
    document = create_exchange_document(root, blueprint)
    payload = document.model_dump(mode="json")
    payload["construction_plan"]["steps"][0]["title"] = "Altered step"

    from worldengine.integrations.unreal.exchange import UnrealExchangeDocument

    with pytest.raises(ValueError, match="steps"):
        UnrealExchangeDocument.model_validate(payload)


def test_exchange_rejects_invalid_json_root(tmp_path: Path) -> None:
    path = tmp_path / "invalid.json"
    path.write_text(json.dumps(["not", "an", "object"]), encoding="utf-8")

    with pytest.raises(ValueError, match="root"):
        load_exchange_document(path)
