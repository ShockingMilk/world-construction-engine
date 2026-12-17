"""Prepare the local PySide6 deployment configuration."""

from __future__ import annotations

import argparse
import configparser
import shutil
import subprocess
import sys
import tomllib
from pathlib import Path, PurePosixPath, PureWindowsPath
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[1]
PROJECT_FILE = PROJECT_ROOT / "pyproject.toml"
DEPLOYMENT_SPEC = PROJECT_ROOT / "pysidedeploy.spec"

HOST_PLATFORMS = {
    "darwin": "macos",
    "win32": "windows",
    "linux": "linux",
}


def is_absolute_project_path(value: str) -> bool:
    """Recognize absolute paths regardless of the host operating system."""

    posix_path = PurePosixPath(value)
    windows_path = PureWindowsPath(value)

    return (
        Path(value).is_absolute()
        or posix_path.is_absolute()
        or bool(windows_path.drive or windows_path.root)
    )


def load_deployment_settings(
    project_file: Path,
) -> dict[str, Any]:
    """Load and validate the canonical PySide6 deployment settings."""

    project_data = tomllib.loads(project_file.read_text(encoding="utf-8"))

    try:
        settings = project_data["tool"]["pyside6"]["deploy"]

    except (KeyError, TypeError) as exc:
        raise ValueError("pyproject.toml must define [tool.pyside6.deploy].") from exc

    if not isinstance(settings, dict):
        raise ValueError("[tool.pyside6.deploy] must be a TOML table.")

    required = (
        "title",
        "input_file",
        "exec_directory",
        "mode",
        "extra_args",
    )

    missing = [
        key
        for key in required
        if (not isinstance(settings.get(key), str) or not settings[key].strip())
    ]

    if missing:
        raise ValueError("Missing or invalid PySide6 deployment settings: " + ", ".join(missing))

    for setting_name in ("input_file", "exec_directory"):
        if is_absolute_project_path(settings[setting_name]):
            raise ValueError(f"The PySide6 deployment {setting_name} must be project-relative.")

    launcher = project_file.parent / settings["input_file"]

    if not launcher.is_file():
        raise FileNotFoundError(f"Configured PySide6 launcher does not exist: {launcher}")

    if settings["mode"] != "standalone":
        raise ValueError("WCE desktop deployment must use standalone mode.")

    return settings


def ensure_deployment_spec(spec_path: Path) -> None:
    """Create the local deployment spec only when it does not exist."""

    if spec_path.is_file():
        return

    executable = shutil.which("pyside6-deploy")

    if executable is None:
        raise FileNotFoundError("pyside6-deploy was not found. Install the WCE GUI extra first.")

    subprocess.run(
        [executable, "--init"],
        cwd=PROJECT_ROOT,
        check=True,
    )

    if not spec_path.is_file():
        raise FileNotFoundError(
            "PySide6 deployment initialization did not create pysidedeploy.spec."
        )


def normalize_deployment_spec(
    spec_path: Path,
    settings: dict[str, Any],
    platform_name: str | None = None,
) -> None:
    """Apply project-owned settings while preserving generated platform settings."""

    parser = configparser.ConfigParser(interpolation=None)

    try:
        loaded_files = parser.read(
            spec_path,
            encoding="utf-8",
        )

    except configparser.Error as exc:
        raise ValueError(f"Invalid deployment configuration {spec_path}: {exc}") from exc

    if not loaded_files:
        raise ValueError(f"Unable to read deployment configuration: {spec_path}")

    for section in ("app", "nuitka"):
        if not parser.has_section(section):
            raise ValueError(f"Deployment configuration is missing its [{section}] section.")

    parser["app"]["title"] = str(settings["title"])
    parser["app"]["project_dir"] = "."
    parser["app"]["input_file"] = str(settings["input_file"])
    parser["app"]["project_file"] = "pyproject.toml"
    parser["app"]["exec_directory"] = str(settings["exec_directory"])

    parser["nuitka"]["mode"] = str(settings["mode"])
    extra_args = str(settings["extra_args"]).split()

    if platform_name == "windows" and "--assume-yes-for-downloads" not in extra_args:
        extra_args.append("--assume-yes-for-downloads")

    parser["nuitka"]["extra_args"] = " ".join(extra_args)

    with spec_path.open(
        "w",
        encoding="utf-8",
        newline="\n",
    ) as file:
        parser.write(file)


def build_parser() -> argparse.ArgumentParser:
    """Build command-line arguments for deployment preparation."""

    parser = argparse.ArgumentParser(
        description=("Prepare the local WCE PySide6 deployment configuration.")
    )

    parser.add_argument(
        "--platform",
        choices=("macos", "windows", "linux"),
        required=True,
    )

    return parser


def validate_host_platform(platform_name: str) -> None:
    """Ensure a native build is prepared on its matching operating system."""

    host_platform = HOST_PLATFORMS.get(sys.platform)

    if host_platform != platform_name:
        raise ValueError(
            f"Requested {platform_name} deployment on a "
            f"{host_platform or sys.platform} host. "
            "Build each standalone application on its native operating system."
        )


def main() -> int:
    """Prepare the local deployment configuration."""

    arguments = build_parser().parse_args()

    try:
        validate_host_platform(arguments.platform)

        settings = load_deployment_settings(PROJECT_FILE)

        ensure_deployment_spec(DEPLOYMENT_SPEC)

        normalize_deployment_spec(
            DEPLOYMENT_SPEC,
            settings,
            arguments.platform,
        )

    except (
        OSError,
        ValueError,
        KeyError,
        configparser.Error,
        subprocess.CalledProcessError,
    ) as exc:
        print(
            f"WCE deployment preparation failed: {exc}",
            file=sys.stderr,
        )
        return 1

    print(f"Deployment configuration prepared: {DEPLOYMENT_SPEC}")
    print(f"Platform: {arguments.platform}")
    print(f"Entry point: {settings['input_file']}")
    print("Project file: pyproject.toml")
    print(f"Mode: {settings['mode']}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
