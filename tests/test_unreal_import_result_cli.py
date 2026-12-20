"""Tests for importing an Unreal result manifest through the WCE CLI."""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

import pytest

import worldengine.cli as cli
from worldengine.integrations.unreal.exchange import (
    create_exchange_document,
    write_exchange_document,
)
from worldengine.integrations.unreal.result import create_result_document, write_result_document


def _project(tmp_path: Path) -> tuple[Path, Path]:
    root = tmp_path / "project"
    blueprints = root / "blueprints"
    blueprints.mkdir(parents=True)
    (root / "wce-project.yaml").write_text(
        """\
schema_version: "1.0"
project:
  id: "11111111-1111-4111-8111-111111111111"
  name: "Result CLI Test"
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
                "object_path": "/Game/Maps/Main.Main:PersistentLevel.Actor_0",
            }
        ],
    )


def test_import_result_parser_accepts_paths(tmp_path: Path) -> None:
    arguments = cli.build_parser().parse_args(
        [
            "unreal",
            "import-result",
            str(tmp_path),
            str(tmp_path / "exchange.json"),
            str(tmp_path / "result.json"),
        ]
    )
    assert arguments.command == "unreal"
    assert arguments.unreal_command == "import-result"


def test_import_result_registers_valid_manifest(tmp_path: Path, monkeypatch, capsys) -> None:
    root, blueprint = _project(tmp_path)
    exchange = create_exchange_document(root, blueprint)
    exchange_path = tmp_path / "exchange.json"
    result_path = tmp_path / "result.json"
    write_exchange_document(exchange, exchange_path)
    write_result_document(_result(exchange), result_path)
    imported = {}

    class FakeAssets:
        def list(
            self,
            project_id,
            *,
            category=None,
            tag=None,
            query=None,
        ):
            return []

        def import_file(self, project_id, source_path, **kwargs):
            imported.update(project_id=project_id, source_path=source_path, **kwargs)
            return SimpleNamespace(id="asset-123", relative_path="generated/result.json")

    context = SimpleNamespace(
        project_service=SimpleNamespace(
            open=lambda path: SimpleNamespace(project_id=exchange.project.id)
        ),
        asset_service=FakeAssets(),
    )
    monkeypatch.setattr(cli, "load_settings", lambda config: object())
    monkeypatch.setattr(cli, "create_application_context", lambda settings: context)

    code = cli.main(["unreal", "import-result", str(root), str(exchange_path), str(result_path)])

    assert code == 0
    assert imported["project_id"] == exchange.project.id
    assert imported["category"] == "generated"
    assert imported["tags"] == ["unreal", "wcebridge"]
    assert imported["metadata"]["source_export_id"] == exchange.export_id
    assert "registered successfully" in capsys.readouterr().out


def test_import_result_rejects_stale_blueprint_before_registration(
    tmp_path: Path, monkeypatch, capsys
) -> None:
    root, blueprint = _project(tmp_path)
    exchange = create_exchange_document(root, blueprint)
    exchange_path = tmp_path / "exchange.json"
    result_path = tmp_path / "result.json"
    write_exchange_document(exchange, exchange_path)
    write_result_document(_result(exchange), result_path)
    revised = blueprint.read_text(encoding="utf-8").replace("Test World", "Revised World")
    blueprint.write_text(revised, encoding="utf-8")
    monkeypatch.setattr(cli, "load_settings", lambda config: pytest.fail("settings must not load"))

    code = cli.main(["unreal", "import-result", str(root), str(exchange_path), str(result_path)])

    assert code == 1
    assert "current blueprint revision" in capsys.readouterr().err
