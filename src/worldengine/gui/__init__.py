"""Optional desktop interface for World Construction Engine."""

from __future__ import annotations

__all__ = ["main"]


def main() -> int:
    """Launch the optional desktop application."""

    from worldengine.gui.bootstrap import main as run_gui

    return run_gui()
