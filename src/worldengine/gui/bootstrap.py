"""Desktop application startup and configuration resolution."""

from __future__ import annotations

import argparse
import os
import sys
from collections.abc import Mapping
from pathlib import Path

from worldengine.config import EngineConfig, Settings, load_settings

APPLICATION_NAME = "World Construction Engine"
APPLICATION_SHORT_NAME = "WCE"
DEFAULT_CONFIG_FILENAME = "config.yaml"


def default_app_home(
    *,
    platform: str | None = None,
    environ: Mapping[str, str] | None = None,
    home: Path | None = None,
) -> Path:
    """Return a stable per-user application configuration directory."""

    selected_platform = sys.platform if platform is None else platform
    environment = os.environ if environ is None else environ
    home_directory = Path.home() if home is None else Path(home)

    if selected_platform == "darwin":
        return home_directory / "Library" / "Application Support" / APPLICATION_SHORT_NAME

    if selected_platform == "win32":
        appdata = environment.get("APPDATA")
        base = Path(appdata).expanduser() if appdata else (home_directory / "AppData" / "Roaming")
        return base / APPLICATION_SHORT_NAME

    xdg_config_home = environment.get("XDG_CONFIG_HOME")

    if xdg_config_home:
        base = Path(xdg_config_home).expanduser()
    else:
        base = home_directory / ".config"

    return base / APPLICATION_SHORT_NAME


def default_config_path(
    *,
    app_home: Path | None = None,
) -> Path:
    """Return the default GUI configuration file location."""

    root = default_app_home() if app_home is None else Path(app_home)

    return root / "config" / DEFAULT_CONFIG_FILENAME


def resolve_gui_settings(
    config_path: str | Path | None = None,
    *,
    environ: Mapping[str, str] | None = None,
    app_home: Path | None = None,
) -> Settings:
    """Resolve GUI settings without relying on the process working directory.

    Configuration precedence:

    1. Explicit command-line configuration path.
    2. WCE_CONFIG environment variable.
    3. Existing GUI-specific default configuration.
    4. Built-in defaults rooted in the stable GUI application directory.

    Unlike the CLI, the GUI never silently adopts the current working
    directory as its project root.
    """

    environment = os.environ if environ is None else environ
    selected_path = config_path

    if selected_path is None:
        selected_path = environment.get("WCE_CONFIG")

    if selected_path is not None:
        return load_settings(selected_path)

    root = default_app_home() if app_home is None else Path(app_home)
    configured_path = default_config_path(app_home=root)

    if configured_path.is_file():
        return load_settings(configured_path)

    return Settings(
        config=EngineConfig(),
        project_root=root.resolve(),
        config_path=None,
    )


def build_parser() -> argparse.ArgumentParser:
    """Build desktop application command-line arguments."""

    parser = argparse.ArgumentParser(
        prog="wce-gui",
        description="World Construction Engine desktop application",
    )

    parser.add_argument(
        "--config",
        help="Optional path to an engine configuration file.",
    )

    return parser


def main(argv: list[str] | None = None) -> int:
    """Launch the desktop application."""

    parser = build_parser()
    arguments = parser.parse_args(argv)

    try:
        settings = resolve_gui_settings(arguments.config)
    except (OSError, ValueError, KeyError, TypeError) as exc:
        print(f"WCE configuration error: {exc}", file=sys.stderr)
        return 1

    try:
        from PySide6.QtWidgets import QApplication, QMessageBox

        from worldengine.application import create_application_context
        from worldengine.gui.main_window import MainWindow

    except ImportError:
        print(
            "The WCE desktop interface requires the optional GUI dependencies. "
            "Install them with: pip install 'world-construction-engine[gui]'",
            file=sys.stderr,
        )
        return 1

    application = QApplication(sys.argv[:1])
    application.setApplicationName(APPLICATION_NAME)
    application.setOrganizationName("World Construction Engine")

    try:
        context = create_application_context(settings)
        window = MainWindow(context)
        window.show()

    except (OSError, ValueError, KeyError, TypeError, RuntimeError) as exc:
        QMessageBox.critical(
            None,
            "World Construction Engine",
            f"Unable to start the desktop application.\n\n{exc}",
        )
        return 1

    return application.exec()
