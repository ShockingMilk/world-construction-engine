"""Verify that core imports do not require or load the optional GUI."""

from __future__ import annotations

import subprocess
import sys


def test_core_and_lazy_gui_imports_do_not_load_pyside6() -> None:
    script = """
import sys

import worldengine
import worldengine.application
import worldengine.cli
import worldengine.gui

assert "PySide6" not in sys.modules
"""

    result = subprocess.run(
        [sys.executable, "-c", script],
        capture_output=True,
        text=True,
        check=False,
    )

    assert result.returncode == 0, result.stdout + result.stderr


def test_gui_help_is_available_without_loading_qt() -> None:
    result = subprocess.run(
        [sys.executable, "-m", "worldengine.gui", "--help"],
        capture_output=True,
        text=True,
        check=False,
    )

    assert result.returncode == 0, result.stdout + result.stderr
    assert "World Construction Engine desktop application" in result.stdout
