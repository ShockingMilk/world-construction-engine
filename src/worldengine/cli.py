"""World Construction Engine command-line interface."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from worldengine.blueprints import load_blueprint
from worldengine.config import Settings, load_settings
from worldengine.hardware import inspect_hardware
from worldengine.registry import load_registry_directory
from worldengine.storage import StorageLayout
from worldengine.tasks import TaskStore


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="wce",
        description="World Construction Engine",
    )

    parser.add_argument(
        "--config",
        help="Optional path to an engine configuration file.",
    )

    commands = parser.add_subparsers(dest="command", required=True)

    commands.add_parser("init", help="Initialize the local WCE workspace.")
    commands.add_parser("inspect", help="Inspect hardware and storage.")

    validate = commands.add_parser(
        "validate-blueprint",
        help="Validate a world blueprint.",
    )
    validate.add_argument("path", type=Path)

    commands.add_parser(
        "registry-check",
        help="Validate all third-party registries.",
    )

    tasks = commands.add_parser(
        "tasks",
        help="Manage construction tasks.",
    )

    task_commands = tasks.add_subparsers(
        dest="task_command",
        required=True,
    )

    create = task_commands.add_parser(
        "create",
        help="Create a construction task.",
    )
    create.add_argument("name")
    create.add_argument("--description", default="")

    list_command = task_commands.add_parser(
        "list",
        help="List construction tasks.",
    )
    list_command.add_argument("--status", default=None)

    status = task_commands.add_parser(
        "status",
        help="Change a construction task status.",
    )
    status.add_argument("task_id")
    status.add_argument("status")

    return parser


def _initialize(settings: Settings) -> int:
    layout = StorageLayout.from_settings(settings)
    layout.ensure_layout()

    TaskStore(layout.state_root / "tasks.sqlite3")

    print("World Construction Engine workspace initialized.")
    print(f"Internal workspace: {layout.workspace_root}")
    print(f"Asset workspace:    {layout.data_root}")

    return 0


def _inspect(settings: Settings) -> int:
    layout = StorageLayout.from_settings(settings)
    report = inspect_hardware(layout)

    print(report.to_json())

    return 0


def _validate_blueprint(path: Path) -> int:
    blueprint = load_blueprint(path)

    print("Blueprint validation successful.")
    print(f"ID:      {blueprint.id}")
    print(f"Name:    {blueprint.name}")
    print(f"Regions: {len(blueprint.regions)}")

    return 0


def _registry_check(settings: Settings) -> int:
    registries = load_registry_directory(settings.registry_dir)

    print("Registry validation successful.")

    for name, registry in registries.items():
        print(f"{name}: {len(registry.entries)} entries")

    return 0


def _task_command(
    settings: Settings,
    arguments: argparse.Namespace,
) -> int:
    layout = StorageLayout.from_settings(settings)

    # Task management only requires internal operational storage.
    layout.ensure_internal_layout()

    store = TaskStore(layout.state_root / "tasks.sqlite3")

    if arguments.task_command == "create":
        task = store.create_task(
            name=arguments.name,
            description=arguments.description,
        )

        print(json.dumps(task.__dict__, indent=2))
        return 0

    if arguments.task_command == "list":
        tasks = store.list_tasks(status=arguments.status)

        print(
            json.dumps(
                [task.__dict__ for task in tasks],
                indent=2,
            )
        )
        return 0

    if arguments.task_command == "status":
        task = store.set_status(
            arguments.task_id,
            arguments.status,
        )

        print(json.dumps(task.__dict__, indent=2))
        return 0

    return 2


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    arguments = parser.parse_args(argv)

    try:
        settings = load_settings(arguments.config)

        if arguments.command == "init":
            return _initialize(settings)

        if arguments.command == "inspect":
            return _inspect(settings)

        if arguments.command == "validate-blueprint":
            return _validate_blueprint(arguments.path)

        if arguments.command == "registry-check":
            return _registry_check(settings)

        if arguments.command == "tasks":
            return _task_command(settings, arguments)

        parser.print_help()
        return 0

    except (OSError, ValueError, KeyError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())