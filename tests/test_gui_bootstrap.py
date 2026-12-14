"""Tests for desktop startup and configuration resolution."""

from __future__ import annotations

from pathlib import Path

import pytest

from worldengine.gui.bootstrap import (
    default_app_home,
    default_config_path,
    resolve_gui_settings,
)


def test_default_app_home_uses_macos_application_support(tmp_path: Path) -> None:
    result = default_app_home(
        platform="darwin",
        home=tmp_path,
        environ={},
    )

    assert result == tmp_path / "Library" / "Application Support" / "WCE"


def test_default_app_home_uses_windows_appdata(tmp_path: Path) -> None:
    appdata = tmp_path / "Roaming"

    result = default_app_home(
        platform="win32",
        home=tmp_path,
        environ={"APPDATA": str(appdata)},
    )

    assert result == appdata / "WCE"


def test_default_app_home_uses_windows_fallback(tmp_path: Path) -> None:
    result = default_app_home(
        platform="win32",
        home=tmp_path,
        environ={},
    )

    assert result == tmp_path / "AppData" / "Roaming" / "WCE"


def test_default_app_home_respects_xdg_config_home(tmp_path: Path) -> None:
    xdg_root = tmp_path / "custom-config"

    result = default_app_home(
        platform="linux",
        home=tmp_path,
        environ={"XDG_CONFIG_HOME": str(xdg_root)},
    )

    assert result == xdg_root / "WCE"


def test_default_app_home_uses_linux_fallback(tmp_path: Path) -> None:
    result = default_app_home(
        platform="linux",
        home=tmp_path,
        environ={},
    )

    assert result == tmp_path / ".config" / "WCE"


def test_default_config_path_is_inside_config_directory(tmp_path: Path) -> None:
    assert default_config_path(app_home=tmp_path) == (tmp_path / "config" / "config.yaml")


def test_gui_defaults_do_not_depend_on_working_directory(tmp_path: Path) -> None:
    app_home = tmp_path / "application"

    settings = resolve_gui_settings(
        environ={},
        app_home=app_home,
    )

    assert settings.project_root == app_home.resolve()
    assert settings.config_path is None


def test_gui_loads_default_config_when_present(tmp_path: Path) -> None:
    app_home = tmp_path / "application"
    config_path = default_config_path(app_home=app_home)

    config_path.parent.mkdir(parents=True)
    config_path.write_text(
        """
application:
  name: Test WCE
storage:
  workspace_root: test-workspace
""".strip(),
        encoding="utf-8",
    )

    settings = resolve_gui_settings(
        environ={},
        app_home=app_home,
    )

    assert settings.config.application.name == "Test WCE"
    assert settings.config_path == config_path.resolve()
    assert settings.project_root == app_home.resolve()
    assert settings.workspace_root == app_home / "test-workspace"


def test_explicit_config_takes_precedence_over_environment(
    tmp_path: Path,
) -> None:
    explicit = tmp_path / "explicit.yaml"
    environment = tmp_path / "environment.yaml"

    explicit.write_text(
        "application:\n  name: Explicit\n",
        encoding="utf-8",
    )
    environment.write_text(
        "application:\n  name: Environment\n",
        encoding="utf-8",
    )

    settings = resolve_gui_settings(
        explicit,
        environ={"WCE_CONFIG": str(environment)},
        app_home=tmp_path / "application",
    )

    assert settings.config.application.name == "Explicit"


def test_environment_config_is_used_when_no_explicit_path(
    tmp_path: Path,
) -> None:
    configured = tmp_path / "environment.yaml"
    configured.write_text(
        "application:\n  name: Environment\n",
        encoding="utf-8",
    )

    settings = resolve_gui_settings(
        environ={"WCE_CONFIG": str(configured)},
        app_home=tmp_path / "application",
    )

    assert settings.config.application.name == "Environment"


def test_missing_explicit_config_fails_clearly(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError):
        resolve_gui_settings(
            tmp_path / "missing.yaml",
            environ={},
            app_home=tmp_path / "application",
        )


def test_invalid_default_config_is_not_silently_ignored(
    tmp_path: Path,
) -> None:
    app_home = tmp_path / "application"
    config_path = default_config_path(app_home=app_home)

    config_path.parent.mkdir(parents=True)
    config_path.write_text(
        "unknown-setting: true\n",
        encoding="utf-8",
    )

    with pytest.raises(ValueError):
        resolve_gui_settings(
            environ={},
            app_home=app_home,
        )
