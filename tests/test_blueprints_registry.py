"""Blueprint and registry tests."""

from __future__ import annotations

from pathlib import Path

import pytest

from worldengine.blueprints import (
    WorldBlueprint,
    load_blueprint,
)
from worldengine.registry import (
    load_registry,
    load_registry_directory,
)


def test_example_blueprint_loads(project_root: Path) -> None:
    path = project_root / "examples" / "blueprints" / "minimal-world.yaml"

    blueprint = load_blueprint(path)

    assert blueprint.id == "example-world"
    assert blueprint.name == "Example World"
    assert len(blueprint.regions) == 2


def test_blueprint_rejects_invalid_world_id() -> None:
    with pytest.raises(ValueError):
        WorldBlueprint.model_validate(
            {
                "schema_version": "1.0",
                "id": "Invalid World ID",
                "name": "Invalid World",
            }
        )


def test_blueprint_rejects_duplicate_region_ids() -> None:
    with pytest.raises(ValueError):
        WorldBlueprint.model_validate(
            {
                "schema_version": "1.0",
                "id": "test-world",
                "name": "Test World",
                "regions": [
                    {
                        "id": "same-region",
                        "name": "Region One",
                        "biome": "forest",
                    },
                    {
                        "id": "same-region",
                        "name": "Region Two",
                        "biome": "desert",
                    },
                ],
            }
        )


def test_blueprint_rejects_invalid_elevation() -> None:
    with pytest.raises(ValueError):
        WorldBlueprint.model_validate(
            {
                "schema_version": "1.0",
                "id": "test-world",
                "name": "Test World",
                "regions": [
                    {
                        "id": "test-region",
                        "name": "Test Region",
                        "biome": "forest",
                        "elevation_min_m": 1000,
                        "elevation_max_m": 500,
                    }
                ],
            }
        )


def test_blueprint_rejects_unknown_fields() -> None:
    with pytest.raises(ValueError):
        WorldBlueprint.model_validate(
            {
                "schema_version": "1.0",
                "id": "test-world",
                "name": "Test World",
                "unexpected_field": True,
            }
        )


def test_blueprint_rejects_invalid_yaml_root(tmp_path: Path) -> None:
    path = tmp_path / "invalid.yaml"
    path.write_text("- this is a list\n", encoding="utf-8")

    with pytest.raises(ValueError):
        load_blueprint(path)


def test_all_registries_load(project_root: Path) -> None:
    directory = project_root / "config" / "registry"

    registries = load_registry_directory(directory)

    assert set(registries) == {"tools", "models", "datasets"}


def test_tool_registry_contains_candidates(project_root: Path) -> None:
    path = project_root / "config" / "registry" / "tools.yaml"

    registry = load_registry(path)

    assert registry.kind == "tool"
    assert len(registry.entries) >= 1


def test_registry_rejects_duplicate_ids(tmp_path: Path) -> None:
    path = tmp_path / "duplicate.yaml"

    path.write_text(
        """
kind: tool
schema_version: "1.0"
entries:
  - id: duplicate
    name: First
    provider: Example
    version: "1.0"
    category: test
    purpose: Test
    source_url: "https://example.invalid"
    license: UNVERIFIED
  - id: duplicate
    name: Second
    provider: Example
    version: "1.0"
    category: test
    purpose: Test
    source_url: "https://example.invalid"
    license: UNVERIFIED
""",
        encoding="utf-8",
    )

    with pytest.raises(ValueError):
        load_registry(path)


def test_registry_rejects_invalid_status(tmp_path: Path) -> None:
    path = tmp_path / "invalid.yaml"

    path.write_text(
        """
kind: tool
schema_version: "1.0"
entries:
  - id: invalid-status
    name: Test
    provider: Example
    version: "1.0"
    category: test
    purpose: Test
    source_url: "https://example.invalid"
    license: UNVERIFIED
    status: approved-without-review
""",
        encoding="utf-8",
    )

    with pytest.raises(ValueError):
        load_registry(path)
