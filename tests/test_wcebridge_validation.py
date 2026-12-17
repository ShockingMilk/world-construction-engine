"""Cross-runtime contract tests for the WCEBridge standard-library validator."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

from worldengine.integrations.unreal.exchange import create_exchange_document

PLUGIN_PYTHON = Path(__file__).resolve().parents[1] / "Plugins" / "WCEBridge" / "Content" / "Python"
if str(PLUGIN_PYTHON) not in sys.path:
    sys.path.insert(0, str(PLUGIN_PYTHON))

from wcebridge.validation import validate_exchange  # noqa: E402


def _project(tmp_path: Path) -> tuple[Path, Path]:
    root = tmp_path / "project"
    blueprints = root / "blueprints"
    blueprints.mkdir(parents=True)
    (root / "wce-project.yaml").write_text(
        """\
schema_version: "1.0"
project:
  id: "11111111-1111-4111-8111-111111111111"
  name: "Bridge Test"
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


def test_plugin_validator_accepts_wce_export(tmp_path: Path) -> None:
    root, blueprint = _project(tmp_path)
    document = create_exchange_document(root, blueprint).model_dump(mode="json")
    assert validate_exchange(document)["export_id"] == document["export_id"]


def test_plugin_validator_rejects_tampered_blueprint(tmp_path: Path) -> None:
    root, blueprint = _project(tmp_path)
    document = create_exchange_document(root, blueprint).model_dump(mode="json")
    document["blueprint_document"]["name"] = "Tampered"
    with pytest.raises(ValueError, match="fingerprint"):
        validate_exchange(document)


def test_plugin_validator_rejects_unsupported_format(tmp_path: Path) -> None:
    root, blueprint = _project(tmp_path)
    document = create_exchange_document(root, blueprint).model_dump(mode="json")
    document["format_version"] = "9.0.0"
    with pytest.raises(ValueError, match="Unsupported"):
        validate_exchange(document)


def test_plugin_validator_rejects_inconsistent_plan_dependencies(tmp_path: Path) -> None:
    root, blueprint = _project(tmp_path)
    document = create_exchange_document(root, blueprint).model_dump(mode="json")
    document["construction_plan"]["steps"][1]["dependencies"] = []
    with pytest.raises(ValueError, match="dependency"):
        validate_exchange(document)
