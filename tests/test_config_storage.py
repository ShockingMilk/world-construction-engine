"""Configuration and storage tests."""

from __future__ import annotations

from pathlib import Path

import pytest

from worldengine.config import load_settings
from worldengine.storage import StorageLayout


def test_configuration_loads(settings) -> None:
    assert settings.config.application.name == "WCE Test"
    assert settings.config.application.version == "0.1.0"


def test_configuration_resolves_workspace(settings) -> None:
    expected = settings.project_root / ".wce" / "workspace"

    assert settings.workspace_root == expected.resolve()


def test_storage_layout_uses_internal_workspace(settings) -> None:
    layout = StorageLayout.from_settings(settings)

    assert layout.state_root == settings.workspace_root / "state"
    assert layout.data_root == settings.workspace_root / "data"


def test_storage_layout_creates_directories(settings) -> None:
    layout = StorageLayout.from_settings(settings)
    layout.ensure_layout()

    assert layout.workspace_root.is_dir()
    assert layout.state_root.is_dir()
    assert layout.logs_root.is_dir()

    for category in (
        "assets",
        "references",
        "models",
        "generated",
        "cache",
        "checkpoints",
    ):
        assert layout.category_path(category).is_dir()


def test_storage_rejects_unknown_category(settings) -> None:
    layout = StorageLayout.from_settings(settings)

    with pytest.raises(ValueError):
        layout.category_path("unknown")


def test_storage_rejects_parent_traversal(settings) -> None:
    layout = StorageLayout.from_settings(settings)

    with pytest.raises(ValueError):
        layout.resolve_asset_path("assets", "../outside.txt")


def test_storage_rejects_absolute_asset_path(settings) -> None:
    layout = StorageLayout.from_settings(settings)

    with pytest.raises(ValueError):
        layout.resolve_asset_path("assets", Path("/outside/file.txt"))


def test_storage_resolves_valid_asset_path(settings) -> None:
    layout = StorageLayout.from_settings(settings)

    result = layout.resolve_asset_path(
        "references",
        "concept-art/example.png",
    )

    assert result == (
        layout.data_root / "references" / "concept-art" / "example.png"
    ).resolve()


def test_external_storage_is_used_when_configured(
    settings_root: Path,
    tmp_path: Path,
) -> None:
    external = tmp_path / "external"
    external.mkdir()

    config_path = settings_root / "config" / "engine.local.yaml"
    config_path.write_text(
        f"""
storage:
  workspace_root: ".wce/workspace"
  external_storage_root: "{external.as_posix()}"
  keep_state_internal: true
""",
        encoding="utf-8",
    )

    settings = load_settings(config_path)
    layout = StorageLayout.from_settings(settings)

    assert layout.data_root == external.resolve()
    assert layout.state_root == settings.workspace_root / "state"


def test_configuration_rejects_unknown_settings(
    settings_root: Path,
) -> None:
    config_path = settings_root / "config" / "engine.local.yaml"
    config_path.write_text(
        """
unexpected_setting: true
""",
        encoding="utf-8",
    )

    with pytest.raises(ValueError):
        load_settings(config_path)


def test_configuration_rejects_missing_file(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError):
        load_settings(tmp_path / "missing.yaml")