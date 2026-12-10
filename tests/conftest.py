"""Shared test fixtures."""

from __future__ import annotations

from pathlib import Path

import pytest

from worldengine.config import load_settings


@pytest.fixture
def project_root() -> Path:
    return Path(__file__).resolve().parents[1]


@pytest.fixture
def settings_root(tmp_path: Path) -> Path:
    root = tmp_path / "project"
    config_dir = root / "config"
    config_dir.mkdir(parents=True)

    config_path = config_dir / "engine.local.yaml"
    config_path.write_text(
        """
application:
  name: WCE Test
  version: "0.1.0"
  log_level: INFO

storage:
  workspace_root: ".wce/workspace"
  external_storage_root: null
  keep_state_internal: true

registry:
  directory: "config/registry"

construction:
  require_blueprint_validation: true
  require_human_approval_for_specification_changes: true
""",
        encoding="utf-8",
    )

    return root


@pytest.fixture
def settings(settings_root: Path):
    return load_settings(settings_root / "config" / "engine.local.yaml")
