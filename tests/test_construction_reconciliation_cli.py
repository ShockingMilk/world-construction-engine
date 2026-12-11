"""Tests for construction reconciliation CLI arguments."""

from pathlib import Path

from worldengine.cli import build_parser


def test_construct_reconcile_arguments() -> None:
    arguments = build_parser().parse_args(
        [
            "construct",
            "reconcile",
            "examples/blueprints/old-world.yaml",
            "examples/blueprints/new-world.yaml",
        ]
    )

    assert arguments.command == "construct"
    assert arguments.construct_command == "reconcile"
    assert arguments.old_blueprint == Path("examples/blueprints/old-world.yaml")
    assert arguments.new_blueprint == Path("examples/blueprints/new-world.yaml")


def test_construct_reconcile_accepts_global_config() -> None:
    arguments = build_parser().parse_args(
        [
            "--config",
            "config/settings.yaml",
            "construct",
            "reconcile",
            "old.yaml",
            "new.yaml",
        ]
    )

    assert arguments.config == "config/settings.yaml"
    assert arguments.construct_command == "reconcile"
