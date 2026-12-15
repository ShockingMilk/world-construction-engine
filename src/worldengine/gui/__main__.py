"""Support launching WCE with ``python -m worldengine.gui``."""

from __future__ import annotations


def main() -> int:
    """Launch the optional desktop application."""

    from worldengine.gui import main as run_gui

    return run_gui()


if __name__ == "__main__":
    raise SystemExit(main())
