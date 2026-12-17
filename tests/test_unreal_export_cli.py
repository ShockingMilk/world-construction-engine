"""Tests for the WCE Unreal export CLI."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from worldengine.cli import build_parser, main
from worldengine.integrations.unreal.exchange import load_exchange_document


def _project(tmp_path: Path) -> tuple[Path, Path]:
    root = tmp_path / "project"
    blueprints = root / "blueprints"
    blueprints.mkdir(parents=True)

    (root / "wce-project.yaml").write_text(
        """
schema_version: "1.0"
project:
  id: "11111111-1111-4111-8111-111111111111"
  name: "CLI Export Test"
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
description: CLI export test world
units: metric
regions:
  - id: northern-region
    name: Northern Region
    biome: forest
    elevation_min_m: 100
    elevation_max_m: 900
rules:
  gravity_m_s2: 9.81
""",
        encoding="utf-8",
    )

    return root, blueprint


def test_unreal_export_parser_accepts_required_arguments(tmp_path: Path) -> None:
    project, blueprint = _project(tmp_path)
    output = tmp_path / "exchange.json"

    arguments = build_parser().parse_args(
        [
            "unreal",
            "export",
            str(project),
            str(blueprint),
            "--output",
            str(output),
        ]
    )

    assert arguments.command == "unreal"
    assert arguments.unreal_command == "export"
    assert arguments.project_path == project
    assert arguments.blueprint_path == blueprint
    assert arguments.output == output
    assert arguments.overwrite is False


def test_unreal_export_creates_valid_exchange_file(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    project, blueprint = _project(tmp_path)
    output = tmp_path / "exports" / "exchange.json"

    result = main(
        [
            "unreal",
            "export",
            str(project),
            str(blueprint),
            "--output",
            str(output),
        ]
    )

    captured = capsys.readouterr()

    assert result == 0
    assert output.is_file()
    assert "export created successfully" in captured.out.lower()
    assert "schematic" in captured.out.lower()

    document = load_exchange_document(output)
    assert document.project.name == "CLI Export Test"
    assert document.blueprint.id == "test-world"


def test_unreal_export_does_not_overwrite_existing_file(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    project, blueprint = _project(tmp_path)
    output = tmp_path / "exchange.json"
    original = '{"existing": true}\n'
    output.write_text(original, encoding="utf-8")

    result = main(
        [
            "unreal",
            "export",
            str(project),
            str(blueprint),
            "--output",
            str(output),
        ]
    )

    captured = capsys.readouterr()

    assert result == 1
    assert "File exists" in captured.err
    assert output.read_text(encoding="utf-8") == original


def test_unreal_export_can_explicitly_overwrite_existing_file(
    tmp_path: Path,
) -> None:
    project, blueprint = _project(tmp_path)
    output = tmp_path / "exchange.json"
    output.write_text('{"old": true}\n', encoding="utf-8")

    result = main(
        [
            "unreal",
            "export",
            str(project),
            str(blueprint),
            "--output",
            str(output),
            "--overwrite",
        ]
    )

    assert result == 0
    document = load_exchange_document(output)
    assert document.blueprint.id == "test-world"


@pytest.mark.parametrize("protected_target", ["blueprint", "manifest"])
def test_unreal_export_refuses_to_replace_project_inputs(
    tmp_path: Path,
    protected_target: str,
    capsys: pytest.CaptureFixture[str],
) -> None:
    project, blueprint = _project(tmp_path)
    output = blueprint if protected_target == "blueprint" else project / "wce-project.yaml"
    original = output.read_text(encoding="utf-8")

    result = main(
        [
            "unreal",
            "export",
            str(project),
            str(blueprint),
            "--output",
            str(output),
            "--overwrite",
        ]
    )

    captured = capsys.readouterr()

    assert result == 1
    assert "cannot replace" in captured.err
    assert output.read_text(encoding="utf-8") == original


def test_unreal_export_rejects_blueprint_outside_project(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    project, _ = _project(tmp_path)
    outside = tmp_path / "outside.yaml"
    outside.write_text("id: outside", encoding="utf-8")
    output = tmp_path / "exchange.json"

    result = main(
        [
            "unreal",
            "export",
            str(project),
            str(outside),
            "--output",
            str(output),
        ]
    )

    captured = capsys.readouterr()

    assert result == 1
    assert "inside the selected WCE project" in captured.err
    assert not output.exists()


def test_unreal_export_rejects_invalid_blueprint(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    project, blueprint = _project(tmp_path)
    blueprint.write_text(
        json.dumps({"id": "INVALID ID", "name": "Invalid"}),
        encoding="utf-8",
    )
    output = tmp_path / "exchange.json"

    result = main(
        [
            "unreal",
            "export",
            str(project),
            str(blueprint),
            "--output",
            str(output),
        ]
    )

    captured = capsys.readouterr()

    assert result == 1
    assert "validation" in captured.err.lower()
    assert not output.exists()
