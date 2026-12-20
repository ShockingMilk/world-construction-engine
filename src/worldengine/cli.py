"""World Construction Engine command-line interface."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from worldengine.application import (
    ApplicationContext,
    create_application_context,
)
from worldengine.config import load_settings
from worldengine.integrations.unreal.exchange import (
    create_exchange_document,
    load_exchange_document,
    write_exchange_document,
)
from worldengine.integrations.unreal.registration import (
    find_registered_result_assets,
)
from worldengine.integrations.unreal.result import (
    load_result_document,
    validate_result_against_exchange,
)
from worldengine.projects.manifest import (
    PROJECT_MANIFEST_FILENAME,
    load_project_manifest,
)


def build_parser() -> argparse.ArgumentParser:
    """Build the WCE command-line argument parser."""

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
        help="Import, inspect, and reconcile construction plans.",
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
        help="Inspect an imported plan, its tasks, artifacts, and history.",
    )
    construct_inspect.add_argument("plan_id")

    construct_reconcile = construct_commands.add_parser(
        "reconcile",
        help="Reconcile an imported plan against a revised blueprint.",
    )
    construct_reconcile.add_argument("old_blueprint", type=Path)
    construct_reconcile.add_argument("new_blueprint", type=Path)

    unreal = commands.add_parser(
        "unreal",
        help="Exchange validated WCE project data with Unreal Engine.",
    )
    unreal_commands = unreal.add_subparsers(
        dest="unreal_command",
        required=True,
    )

    unreal_export = unreal_commands.add_parser(
        "export",
        help="Export a validated project blueprint for Unreal Engine.",
    )
    unreal_export.add_argument(
        "project_path",
        type=Path,
        help="Path to the WCE project directory.",
    )
    unreal_export.add_argument(
        "blueprint_path",
        type=Path,
        help="Path to a blueprint inside the selected project.",
    )
    unreal_export.add_argument(
        "--output",
        type=Path,
        required=True,
        help="Destination path for the versioned exchange JSON file.",
    )
    unreal_export.add_argument(
        "--overwrite",
        action="store_true",
        help="Replace an existing exchange file at the output path.",
    )

    unreal_import_result = unreal_commands.add_parser(
        "import-result",
        help="Validate and register an Unreal generation result in a WCE project.",
    )
    unreal_import_result.add_argument("project_path", type=Path)
    unreal_import_result.add_argument("exchange_path", type=Path)
    unreal_import_result.add_argument("result_path", type=Path)

    return parser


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


def _initialize(context: ApplicationContext) -> int:
    """Initialize the local workspace."""

    layout = context.workspace_service.initialize()

    print("World Construction Engine workspace initialized.")
    print(f"Internal workspace: {layout.workspace_root}")
    print(f"Asset workspace:    {layout.data_root}")

    return 0


def _inspect(context: ApplicationContext) -> int:
    """Inspect hardware and configured storage."""

    report = context.workspace_service.inspect()
    print(report.to_json())

    return 0


def _validate_blueprint(
    context: ApplicationContext,
    path: Path,
) -> int:
    """Load and validate a blueprint."""

    blueprint = context.blueprint_service.validate(path)

    print("Blueprint validation successful.")
    print(f"ID:      {blueprint.id}")
    print(f"Name:    {blueprint.name}")
    print(f"Regions: {len(blueprint.regions)}")

    return 0


def _create_plan(
    context: ApplicationContext,
    blueprint_path: Path,
    output_path: Path | None,
) -> int:
    """Create a deterministic plan from a blueprint."""

    plan = context.planning_service.create_from_file(blueprint_path)
    return _write_json(plan.to_dict(), output_path)


def _analyze_impact(
    context: ApplicationContext,
    old_blueprint_path: Path,
    new_blueprint_path: Path,
) -> int:
    """Analyze the differences between two blueprint versions."""

    report = context.planning_service.analyze_files(
        old_blueprint_path,
        new_blueprint_path,
    )

    return _write_json(report.to_dict())


def _registry_check(context: ApplicationContext) -> int:
    """Validate configured third-party registries."""

    registries = context.registry_service.load_all()

    print("Registry validation successful.")

    for name, registry in registries.items():
        print(f"{name}: {len(registry.entries)} entries")

    return 0


def _task_command(
    context: ApplicationContext,
    arguments: argparse.Namespace,
) -> int:
    """Handle standalone task-management commands."""

    service = context.task_service

    if arguments.task_command == "create":
        task = service.create(
            name=arguments.name,
            description=arguments.description,
        )
        return _write_json(task.__dict__)

    if arguments.task_command == "list":
        tasks = service.list(status=arguments.status)
        return _write_json({"tasks": [task.__dict__ for task in tasks]})

    if arguments.task_command == "status":
        task = service.set_status(
            arguments.task_id,
            arguments.status,
        )
        return _write_json(task.__dict__)

    return 2


def _construct_command(
    context: ApplicationContext,
    arguments: argparse.Namespace,
) -> int:
    """Dispatch construction-plan commands through application services."""

    service = context.construction_service

    if arguments.construct_command == "import":
        result = service.import_blueprint(arguments.path)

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

    if arguments.construct_command == "list":
        return _write_json(service.list_plan_tasks(arguments.plan_id))

    if arguments.construct_command == "inspect":
        return _write_json(service.inspect_plan(arguments.plan_id))

    if arguments.construct_command == "reconcile":
        impact, result = service.reconcile_blueprints(
            arguments.old_blueprint,
            arguments.new_blueprint,
        )

        return _write_json(
            {
                "message": "Construction plan reconciliation completed.",
                "impact": impact.to_dict(),
                "reconciliation": result.to_dict(),
            }
        )

    return 2


def _unreal_export_command(arguments: argparse.Namespace) -> int:
    """Export a validated WCE project blueprint without mutating project state."""

    project_path = arguments.project_path.expanduser().resolve()
    blueprint_path = arguments.blueprint_path.expanduser().resolve()
    output_path = arguments.output.expanduser().resolve()

    protected_paths = {
        (project_path / PROJECT_MANIFEST_FILENAME).resolve(),
        blueprint_path,
    }

    if output_path in protected_paths:
        raise ValueError(
            "The exchange output path cannot replace the project manifest or source blueprint."
        )

    document = create_exchange_document(
        project_path,
        blueprint_path,
    )

    destination = write_exchange_document(
        document,
        output_path,
        overwrite=arguments.overwrite,
    )

    print("Unreal exchange export created successfully.")
    print(f"Project:           {document.project.name}")
    print(f"Blueprint:         {document.blueprint.name}")
    print(f"Blueprint ID:      {document.blueprint.id}")
    print(f"Blueprint revision:{document.blueprint.fingerprint}")
    print(f"Export ID:         {document.export_id}")
    print(f"Format:            {document.format_id} {document.format_version}")
    print(f"Output:            {destination}")
    print()
    print("Spatial note: region placement is schematic, not authoritative geography.")

    return 0


def _unreal_import_result_command(arguments: argparse.Namespace) -> int:
    """Validate a returned Unreal manifest and register it as a generated asset."""

    project_path = arguments.project_path.expanduser().resolve()
    exchange_path = arguments.exchange_path.expanduser().resolve()
    result_path = arguments.result_path.expanduser().resolve()

    if not result_path.is_file():
        raise FileNotFoundError(f"Unreal result manifest does not exist: {result_path}")

    exchange = load_exchange_document(exchange_path)
    result = load_result_document(result_path)
    validate_result_against_exchange(result, exchange)

    manifest = load_project_manifest(project_path)
    if manifest.project.id != result.project_id:
        raise ValueError("Unreal result belongs to a different WCE project.")

    blueprint_path = (project_path / exchange.blueprint.source_path).resolve()
    current_exchange = create_exchange_document(project_path, blueprint_path)
    if current_exchange.export_id != result.source_export_id:
        raise ValueError("The current blueprint revision no longer matches the Unreal result.")

    settings = load_settings(arguments.config)
    context = create_application_context(settings)
    project = context.project_service.open(project_path)

    metadata = {
        "integration": "unreal",
        "result_format_id": result.format_id,
        "result_format_version": result.format_version,
        "result_id": result.result_id,
        "source_export_id": result.source_export_id,
        "blueprint_id": result.blueprint_id,
        "blueprint_fingerprint": result.blueprint_fingerprint,
        "unreal_engine_version": result.unreal_engine_version,
        "wcebridge_version": result.wcebridge_version,
        "level_package": result.level_package,
        "generated_actor_count": len(result.generated_actors),
    }

    existing_records = find_registered_result_assets(
        context.asset_service,
        project.project_id,
        metadata,
    )

    if existing_records:
        existing = existing_records[0]

        print("Unreal result was already registered.")
        print("No duplicate asset was created.")
        print(f"Project ID:       {project.project_id}")
        print(f"Existing Asset:   {existing.id}")
        print(f"Result ID:        {result.result_id}")
        print(f"Existing Records: {len(existing_records)}")
        print(f"Asset path:       {existing.relative_path}")

        if len(existing_records) > 1:
            print(
                "Note: Multiple legacy records already exist for this result. All were preserved."
            )

        return 0

    record = context.asset_service.import_file(
        project.project_id,
        result_path,
        name=f"{result.blueprint_id}-unreal-result.json",
        description=(
            f"Unreal Engine {result.unreal_engine_version} generation result "
            f"for blueprint {result.blueprint_id}."
        ),
        category="generated",
        tags=["unreal", "wcebridge"],
        metadata=metadata,
    )

    print("Unreal result validated and registered successfully.")
    print(f"Project ID:  {project.project_id}")
    print(f"Asset ID:    {record.id}")
    print(f"Result ID:   {result.result_id}")
    print(f"Export ID:   {result.source_export_id}")
    print(f"Actors:      {len(result.generated_actors)}")
    print(f"Asset path:  {record.relative_path}")
    return 0


def main(argv: list[str] | None = None) -> int:
    """Run the command-line application."""

    parser = build_parser()
    arguments = parser.parse_args(argv)

    try:
        # Export is intentionally independent of ApplicationContext.
        # It reads the project manifest and blueprint directly and writes
        # only the explicitly requested exchange document.
        if arguments.command == "unreal":
            if arguments.unreal_command == "export":
                return _unreal_export_command(arguments)
            if arguments.unreal_command == "import-result":
                return _unreal_import_result_command(arguments)

            return 2

        settings = load_settings(arguments.config)
        context = create_application_context(settings)

        if arguments.command == "init":
            return _initialize(context)

        if arguments.command == "inspect":
            return _inspect(context)

        if arguments.command == "validate-blueprint":
            return _validate_blueprint(context, arguments.path)

        if arguments.command == "plan":
            return _create_plan(
                context,
                arguments.path,
                arguments.output,
            )

        if arguments.command == "impact":
            return _analyze_impact(
                context,
                arguments.old_blueprint,
                arguments.new_blueprint,
            )

        if arguments.command == "registry-check":
            return _registry_check(context)

        if arguments.command == "tasks":
            return _task_command(context, arguments)

        if arguments.command == "construct":
            return _construct_command(context, arguments)

        parser.print_help()
        return 0

    except (OSError, ValueError, KeyError, TypeError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
