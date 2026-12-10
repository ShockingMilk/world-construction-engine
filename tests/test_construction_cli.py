"""Tests for construction CLI argument handling."""

from pathlib import Path

from worldengine.cli import build_parser


def test_construct_import_arguments() -> None:
    arguments = build_parser().parse_args(
        [
            "construct",
            "import",
            "examples/blueprints/minimal-world.yaml",
        ]
    )

    assert arguments.command == "construct"
    assert arguments.construct_command == "import"
    assert arguments.path == Path("examples/blueprints/minimal-world.yaml")


def test_construct_list_arguments() -> None:
    arguments = build_parser().parse_args(
        [
            "construct",
            "list",
            "example-world-ba08102f8162",
        ]
    )

    assert arguments.command == "construct"
    assert arguments.construct_command == "list"
    assert arguments.plan_id == "example-world-ba08102f8162"


def test_construct_inspect_arguments() -> None:
    arguments = build_parser().parse_args(
        [
            "construct",
            "inspect",
            "example-world-ba08102f8162",
        ]
    )

    assert arguments.command == "construct"
    assert arguments.construct_command == "inspect"
    assert arguments.plan_id == "example-world-ba08102f8162"


def test_global_config_can_be_used_with_construct_import() -> None:
    arguments = build_parser().parse_args(
        [
            "--config",
            "config/settings.yaml",
            "construct",
            "import",
            "examples/blueprints/minimal-world.yaml",
        ]
    )

    assert arguments.config == "config/settings.yaml"
    assert arguments.construct_command == "import"
