"""World Construction Engine command-line interface."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from worldengine.blueprints import load_blueprint
from worldengine.config import Settings, load_settings
from worldengine.construction import ConstructionManager
from worldengine.hardware import inspect_hardware
from worldengine.planning import (
    analyze_change_impact,
    plan_blueprint,
)
from worldengine.registry import load_registry_directory
from worldengine.storage import StorageLayout
from worldengine.tasks import ConstructionTask, TaskStore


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

    plan = commands.add_parser(
        "plan",
        help="Create a deterministic construction plan from a blueprint.",
    )
    plan.add_argument("path", type=Path)
    plan.add_argument(
        "--output",
        type=Path,
        help="Optional path for the generated JSON construction plan.",
    )

    impact = commands.add_parser(
        "impact",
        help="Analyze construction impact between two blueprint versions.",
    )
    impact.add_argument("old_blueprint", type=Path)
    impact.add_argument("new_blueprint", type=Path)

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

    construct = commands.add_parser(
        "construct",
        help="Import and inspect persistent construction plans.",
    )

    construct_commands = construct.add_subparsers(
        dest="construct_command",
        required=True,
    )

    construct_import = construct_commands.add_parser(
        "import",
        help="Create a plan from a blueprint and import its tasks.",
    )
    construct_import.add_argument("path", type=Path)

    construct_list = construct_commands.add_parser(
        "list",
        help="List tasks associated with an imported construction plan.",
    )
    construct_list.add_argument("plan_id")

    construct_inspect = construct_commands.add_parser(
        "inspect",
        help="Inspect an imported plan and its task details.",
    )
    construct_inspect.add_argument("plan_id")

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


def _write_json(
    value: dict[str, Any],
    output_path: Path | None = None,
) -> int:
    """Print JSON or write it to a requested output path."""

    serialized = json.dumps(
        value,
        indent=2,
        ensure_ascii=False,
        default=str,
    )

    if output_path is None:
        print(serialized)
        return 0

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(
        serialized + "\n",
        encoding="utf-8",
    )

    print(f"Output written to: {output_path}")
    return 0


def _create_plan(
    blueprint_path: Path,
    output_path: Path | None,
) -> int:
    blueprint = load_blueprint(blueprint_path)
    plan = plan_blueprint(blueprint)

    if output_path is None:
        print(
            json.dumps(
                plan.to_dict(),
                indent=2,
                ensure_ascii=False,
            )
        )
    else:
        _write_json(plan.to_dict(), output_path)

    return 0


def _analyze_impact(
    old_blueprint_path: Path,
    new_blueprint_path: Path,
) -> int:
    old_blueprint = load_blueprint(old_blueprint_path)
    new_blueprint = load_blueprint(new_blueprint_path)

    report = analyze_change_impact(
        old_blueprint,
        new_blueprint,
    )

    print(
        json.dumps(
            report.to_dict(),
            indent=2,
            ensure_ascii=False,
        )
    )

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

        print(json.dumps(task.__dict__, indent=2, default=str))
        return 0

    if arguments.task_command == "list":
        tasks = store.list_tasks(status=arguments.status)

        print(
            json.dumps(
                [task.__dict__ for task in tasks],
                indent=2,
                default=str,
            )
        )
        return 0

    if arguments.task_command == "status":
        task = store.set_status(
            arguments.task_id,
            arguments.status,
        )

        print(json.dumps(task.__dict__, indent=2, default=str))
        return 0

    return 2


def _construction_store(settings: Settings) -> tuple[TaskStore, ConstructionManager]:
    """Open the shared internal database for construction operations."""

    layout = StorageLayout.from_settings(settings)

    # Construction tracking must remain available even when the external
    # asset drive is disconnected.
    layout.ensure_internal_layout()

    task_store = TaskStore(layout.state_root / "tasks.sqlite3")
    manager = ConstructionManager(task_store)

    return task_store, manager


def _task_record(
    task: ConstructionTask,
    step_id: str,
    task_store: TaskStore,
    *,
    include_details: bool,
) -> dict[str, Any]:
    """Serialize a task with its construction-plan association."""

    record: dict[str, Any] = {
        "step_id": step_id,
        "task_id": task.id,
        "name": task.name,
        "description": task.description,
        "status": task.status,
    }

    if include_details:
        record.update(
            {
                "payload": task.payload,
                "dependencies": task_store.dependencies(task.id),
            }
        )

        checkpoint = task_store.latest_checkpoint(task.id)
        record["latest_checkpoint"] = None if checkpoint is None else checkpoint.__dict__

    return record


def _construct_command(
    settings: Settings,
    arguments: argparse.Namespace,
) -> int:
    task_store, manager = _construction_store(settings)

    if arguments.construct_command == "import":
        blueprint = load_blueprint(arguments.path)
        plan = plan_blueprint(blueprint)

        result = manager.import_plan(plan)

        return _write_json(
            {
                "message": "Construction plan imported successfully.",
                "plan_id": result.plan_id,
                "blueprint_id": result.blueprint_id,
                "blueprint_fingerprint": result.blueprint_fingerprint,
                "tasks_created": result.tasks_created,
                "tasks_reused": result.tasks_reused,
                "task_count": result.task_count,
                "task_ids": result.task_ids,
            }
        )

    if arguments.construct_command in {"list", "inspect"}:
        plan_id = arguments.plan_id
        task_ids = manager.get_plan_task_ids(plan_id)

        tasks_by_id = {task.id: task for task in manager.get_plan_tasks(plan_id)}

        records = [
            _task_record(
                tasks_by_id[task_id],
                step_id,
                task_store,
                include_details=(arguments.construct_command == "inspect"),
            )
            for step_id, task_id in sorted(task_ids.items())
        ]

        if arguments.construct_command == "list":
            return _write_json(
                {
                    "plan_id": plan_id,
                    "task_count": len(records),
                    "tasks": records,
                }
            )

        construction_metadata = None

        if records:
            construction_metadata = records[0]["payload"].get("construction")

        return _write_json(
            {
                "plan_id": plan_id,
                "construction": construction_metadata,
                "task_count": len(records),
                "tasks": records,
            }
        )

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

        if arguments.command == "plan":
            return _create_plan(
                arguments.path,
                arguments.output,
            )

        if arguments.command == "impact":
            return _analyze_impact(
                arguments.old_blueprint,
                arguments.new_blueprint,
            )

        if arguments.command == "registry-check":
            return _registry_check(settings)

        if arguments.command == "tasks":
            return _task_command(settings, arguments)

        if arguments.command == "construct":
            return _construct_command(settings, arguments)

        parser.print_help()
        return 0

    except (OSError, ValueError, KeyError, TypeError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
