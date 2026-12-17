"""Tests for the shared PySide6 deployment configuration."""

from __future__ import annotations

import configparser
import tomllib
from pathlib import Path

import pytest

from scripts.prepare_gui_deployment import (
    build_parser,
    load_deployment_settings,
    normalize_deployment_spec,
    validate_host_platform,
)

PROJECT_ROOT = Path(__file__).resolve().parents[1]


def test_qt_project_inventory_matches_runtime_python_sources() -> None:
    project_data = tomllib.loads((PROJECT_ROOT / "pyproject.toml").read_text(encoding="utf-8"))

    declared_files = set(project_data["tool"]["pyside6-project"]["files"])
    actual_sources = {
        path.relative_to(PROJECT_ROOT).as_posix()
        for path in (PROJECT_ROOT / "src" / "worldengine").rglob("*.py")
    }

    assert "wce_gui_launcher.py" in declared_files
    assert declared_files == actual_sources | {"wce_gui_launcher.py"}

    for relative_path in declared_files:
        assert (PROJECT_ROOT / relative_path).is_file(), relative_path


def test_deployment_settings_use_dedicated_launcher() -> None:
    settings = load_deployment_settings(PROJECT_ROOT / "pyproject.toml")

    assert settings["title"] == "World Construction Engine"
    assert settings["input_file"] == "wce_gui_launcher.py"
    assert settings["exec_directory"] == "dist"
    assert settings["mode"] == "standalone"
    assert "--disable-ccache" in settings["extra_args"]


def test_normalize_deployment_spec_preserves_generated_platform_settings(
    tmp_path: Path,
) -> None:
    spec_path = tmp_path / "pysidedeploy.spec"
    spec_path.write_text(
        """
[app]
title = Old Title
project_dir = old
input_file = old.py
project_file =
exec_directory = old-dist
icon = local-icon.icns

[python]
python_path = /local/python
packages = Nuitka==4.1.1

[qt]
modules = Core,Gui,Widgets
plugins = platforms

[nuitka]
mode = onefile
extra_args = --old-option
""".strip(),
        encoding="utf-8",
    )

    settings = {
        "title": "World Construction Engine",
        "input_file": "wce_gui_launcher.py",
        "exec_directory": "dist",
        "mode": "standalone",
        "extra_args": "--quiet --noinclude-qt-translations --disable-ccache",
    }

    normalize_deployment_spec(spec_path, settings)

    parser = configparser.ConfigParser(interpolation=None)
    assert parser.read(spec_path, encoding="utf-8")

    assert parser["app"]["title"] == "World Construction Engine"
    assert parser["app"]["project_dir"] == "."
    assert parser["app"]["input_file"] == "wce_gui_launcher.py"
    assert parser["app"]["project_file"] == "pyproject.toml"
    assert parser["app"]["exec_directory"] == "dist"
    assert parser["app"]["icon"] == "local-icon.icns"

    assert parser["python"]["python_path"] == "/local/python"
    assert parser["python"]["packages"] == "Nuitka==4.1.1"
    assert parser["qt"]["modules"] == "Core,Gui,Widgets"
    assert parser["qt"]["plugins"] == "platforms"

    assert parser["nuitka"]["mode"] == "standalone"
    assert parser["nuitka"]["extra_args"] == (
        "--quiet --noinclude-qt-translations --disable-ccache"
    )


def test_deployment_settings_reject_missing_required_values(
    tmp_path: Path,
) -> None:
    project_file = tmp_path / "pyproject.toml"
    project_file.write_text(
        """
[tool.pyside6.deploy]
title = "World Construction Engine"
input_file = "wce_gui_launcher.py"
""".strip(),
        encoding="utf-8",
    )

    try:
        load_deployment_settings(project_file)
    except ValueError as exc:
        assert "exec_directory" in str(exc)
        assert "mode" in str(exc)
        assert "extra_args" in str(exc)
    else:
        raise AssertionError("Incomplete deployment settings were accepted.")


def test_deployment_spec_does_not_receive_platform_metadata_arguments(
    tmp_path: Path,
) -> None:
    spec_path = tmp_path / "pysidedeploy.spec"
    spec_path.write_text(
        """
[app]
title = Old Title
project_dir = .
input_file = old.py
project_file =
exec_directory = dist

[nuitka]
mode = standalone
extra_args = --quiet
""".strip(),
        encoding="utf-8",
    )

    settings = {
        "title": "World Construction Engine",
        "input_file": "wce_gui_launcher.py",
        "exec_directory": "dist",
        "mode": "standalone",
        "extra_args": "--quiet --noinclude-qt-translations --disable-ccache",
    }

    normalize_deployment_spec(spec_path, settings)

    parser = configparser.ConfigParser(interpolation=None)
    assert parser.read(spec_path, encoding="utf-8")

    extra_args = parser["nuitka"]["extra_args"]

    assert extra_args == ("--quiet --noinclude-qt-translations --disable-ccache")
    assert "--macos-app-name" not in extra_args
    assert "--macos-app-version" not in extra_args
    assert "--macos-app-mode" not in extra_args


def test_deployment_parser_accepts_each_supported_platform() -> None:
    parser = build_parser()

    for platform in ("macos", "windows", "linux"):
        arguments = parser.parse_args(["--platform", platform])
        assert arguments.platform == platform


def test_deployment_parser_requires_platform() -> None:
    parser = build_parser()

    with pytest.raises(SystemExit) as exc_info:
        parser.parse_args([])

    assert exc_info.value.code == 2


def test_deployment_parser_rejects_unsupported_platform() -> None:
    parser = build_parser()

    with pytest.raises(SystemExit) as exc_info:
        parser.parse_args(["--platform", "freebsd"])

    assert exc_info.value.code == 2


def test_deployment_settings_reject_non_table_deploy_configuration(
    tmp_path: Path,
) -> None:
    project_file = tmp_path / "pyproject.toml"

    project_file.write_text(
        """
[tool.pyside6]
deploy = "invalid"
""".strip(),
        encoding="utf-8",
    )

    with pytest.raises(
        ValueError,
        match="must be a TOML table",
    ):
        load_deployment_settings(project_file)


def test_deployment_settings_reject_missing_launcher(
    tmp_path: Path,
) -> None:
    project_file = tmp_path / "pyproject.toml"

    project_file.write_text(
        """
[tool.pyside6.deploy]
title = "World Construction Engine"
input_file = "missing_launcher.py"
exec_directory = "dist"
mode = "standalone"
extra_args = "--quiet"
""".strip(),
        encoding="utf-8",
    )

    with pytest.raises(
        FileNotFoundError,
        match="launcher does not exist",
    ):
        load_deployment_settings(project_file)


def test_deployment_settings_reject_absolute_launcher_path(
    tmp_path: Path,
) -> None:
    project_file = tmp_path / "pyproject.toml"

    project_file.write_text(
        """
[tool.pyside6.deploy]
title = "World Construction Engine"
input_file = "/tmp/launcher.py"
exec_directory = "dist"
mode = "standalone"
extra_args = "--quiet"
""".strip(),
        encoding="utf-8",
    )

    with pytest.raises(
        ValueError,
        match="must be project-relative",
    ):
        load_deployment_settings(project_file)


def test_deployment_settings_require_standalone_mode(
    tmp_path: Path,
) -> None:
    project_file = tmp_path / "pyproject.toml"

    (tmp_path / "launcher.py").write_text(
        "pass\n",
        encoding="utf-8",
    )

    project_file.write_text(
        """
[tool.pyside6.deploy]
title = "World Construction Engine"
input_file = "launcher.py"
exec_directory = "dist"
mode = "onefile"
extra_args = "--quiet"
""".strip(),
        encoding="utf-8",
    )

    with pytest.raises(
        ValueError,
        match="must use standalone mode",
    ):
        load_deployment_settings(project_file)


def test_deployment_spec_rejects_missing_required_section(
    tmp_path: Path,
) -> None:
    spec_path = tmp_path / "pysidedeploy.spec"

    spec_path.write_text(
        """
[app]
title = Old Title
""".strip(),
        encoding="utf-8",
    )

    settings = {
        "title": "World Construction Engine",
        "input_file": "wce_gui_launcher.py",
        "exec_directory": "dist",
        "mode": "standalone",
        "extra_args": "--quiet",
    }

    with pytest.raises(
        ValueError,
        match=r"missing its \[nuitka\] section",
    ):
        normalize_deployment_spec(
            spec_path,
            settings,
        )


@pytest.mark.parametrize(
    ("requested", "host", "should_pass"),
    [
        ("macos", "darwin", True),
        ("windows", "win32", True),
        ("linux", "linux", True),
        ("windows", "darwin", False),
        ("linux", "win32", False),
    ],
)
def test_deployment_host_platform_validation(
    monkeypatch: pytest.MonkeyPatch,
    requested: str,
    host: str,
    should_pass: bool,
) -> None:
    import scripts.prepare_gui_deployment as deployment

    monkeypatch.setattr(
        deployment.sys,
        "platform",
        host,
    )

    if should_pass:
        validate_host_platform(requested)

    else:
        with pytest.raises(
            ValueError,
            match="native operating system",
        ):
            validate_host_platform(requested)


def test_windows_deployment_enables_noninteractive_nuitka_downloads(
    tmp_path: Path,
) -> None:
    spec_path = tmp_path / "pysidedeploy.spec"
    spec_path.write_text(
        """
[app]
title = Old Title
project_dir = .
input_file = old.py
project_file =
exec_directory = old-dist

[nuitka]
mode = onefile
extra_args = --old-option
""".strip(),
        encoding="utf-8",
    )

    settings = {
        "title": "World Construction Engine",
        "input_file": "wce_gui_launcher.py",
        "exec_directory": "dist",
        "mode": "standalone",
        "extra_args": "--quiet --noinclude-qt-translations --disable-ccache",
    }

    normalize_deployment_spec(
        spec_path,
        settings,
        "windows",
    )

    parser = configparser.ConfigParser(interpolation=None)
    assert parser.read(spec_path, encoding="utf-8")

    extra_args = parser["nuitka"]["extra_args"].split()

    assert "--assume-yes-for-downloads" in extra_args
    assert "--disable-ccache" in extra_args


@pytest.mark.parametrize(
    "launcher",
    [
        "/tmp/launcher.py",
        "C:\\\\tmp\\\\launcher.py",
        "\\\\server\\\\share\\\\launcher.py",
    ],
)
def test_deployment_settings_reject_absolute_paths_on_all_platforms(
    tmp_path: Path,
    launcher: str,
) -> None:
    project_file = tmp_path / "pyproject.toml"

    project_file.write_text(
        f"""
[tool.pyside6.deploy]
title = "World Construction Engine"
input_file = "{launcher}"
exec_directory = "dist"
mode = "standalone"
extra_args = "--quiet"
""".strip(),
        encoding="utf-8",
    )

    with pytest.raises(
        ValueError,
        match="must be project-relative",
    ):
        load_deployment_settings(project_file)
