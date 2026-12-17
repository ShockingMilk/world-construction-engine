"""Standard-library-only validation for WCE exchange documents."""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import PurePosixPath, PureWindowsPath
from typing import Any

EXCHANGE_FORMAT = "wce.unreal.exchange"
EXCHANGE_VERSION = "1.0.0"
LAYOUT = "schematic-region-grid-v1"
HEX_256 = re.compile(r"^[a-f0-9]{64}$")


def canonical_json(value: Any) -> str:
    return json.dumps(
        value,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    )


def digest(value: Any) -> str:
    return hashlib.sha256(canonical_json(value).encode("utf-8")).hexdigest()


def validate_exchange(document: Any) -> dict[str, Any]:
    if not isinstance(document, dict):
        raise ValueError("Exchange root must be a JSON object.")

    required = {
        "format_id",
        "format_version",
        "export_id",
        "created_at",
        "producer",
        "project",
        "blueprint",
        "blueprint_document",
        "construction_plan",
        "spatial",
    }
    if set(document) != required:
        raise ValueError("Exchange document has missing or unsupported top-level fields.")

    if document["format_id"] != EXCHANGE_FORMAT or document["format_version"] != EXCHANGE_VERSION:
        raise ValueError("Unsupported WCE exchange format or version.")
    if not HEX_256.fullmatch(str(document["export_id"])):
        raise ValueError("Exchange export ID is not a SHA-256 digest.")

    blueprint = document["blueprint"]
    blueprint_doc = document["blueprint_document"]
    project = document["project"]
    plan = document["construction_plan"]
    spatial = document["spatial"]
    if not all(
        isinstance(item, dict) for item in (blueprint, blueprint_doc, project, plan, spatial)
    ):
        raise ValueError("Exchange identity, blueprint, plan, and spatial fields must be objects.")

    expected_fields = {
        "producer": {"name", "version"},
        "project": {"id", "name", "description"},
        "blueprint": {
            "id",
            "name",
            "schema_version",
            "fingerprint",
            "source_path",
            "units",
        },
        "blueprint_document": {
            "schema_version",
            "id",
            "name",
            "description",
            "units",
            "regions",
            "rules",
            "metadata",
        },
        "construction_plan": {
            "id",
            "project_id",
            "blueprint_id",
            "blueprint_fingerprint",
            "schema_version",
            "steps",
        },
        "spatial": {
            "source_geometry_available",
            "source_coordinates_available",
            "unreal_length_unit",
            "preview_layout",
            "preview_is_authoritative_geography",
            "notice",
        },
    }
    for field, expected in expected_fields.items():
        value = document[field]
        if not isinstance(value, dict) or set(value) != expected:
            raise ValueError(f"Exchange {field} has missing or unsupported fields.")

    source_path = blueprint.get("source_path")
    if not isinstance(source_path, str):
        raise ValueError("Blueprint source path is missing.")
    posix = PurePosixPath(source_path)
    windows = PureWindowsPath(source_path)
    if (
        not source_path.strip()
        or posix.is_absolute()
        or windows.is_absolute()
        or windows.drive
        or ".." in posix.parts
        or ".." in windows.parts
        or "\\" in source_path
    ):
        raise ValueError("Blueprint source path is unsafe.")

    if digest(blueprint_doc) != blueprint.get("fingerprint"):
        raise ValueError("Blueprint fingerprint mismatch.")
    for key in ("id", "name", "schema_version", "units"):
        if blueprint_doc.get(key) != blueprint.get(key):
            raise ValueError(f"Embedded blueprint {key} does not match metadata.")

    if not isinstance(blueprint_doc.get("regions"), list):
        raise ValueError("Blueprint regions must be a list.")
    region_ids = []
    region_fields = {
        "id",
        "name",
        "biome",
        "description",
        "elevation_min_m",
        "elevation_max_m",
        "metadata",
    }
    for region in blueprint_doc["regions"]:
        if not isinstance(region, dict) or set(region) != region_fields:
            raise ValueError("Blueprint region has missing or unsupported fields.")
        region_id = region.get("id")
        if not isinstance(region_id, str) or not re.fullmatch(
            r"[a-z0-9]+(?:-[a-z0-9]+)*", region_id
        ):
            raise ValueError("Blueprint region ID is invalid.")
        region_ids.append(region_id)
    if len(region_ids) != len(set(region_ids)):
        raise ValueError("Blueprint regions contain duplicate IDs.")

    if not isinstance(project.get("id"), str) or not project["id"].strip():
        raise ValueError("Project identity is missing.")
    if not isinstance(project.get("name"), str) or not project["name"].strip():
        raise ValueError("Project name is missing.")
    if document["producer"].get("name") != "World Construction Engine":
        raise ValueError("Unexpected exchange producer.")

    if plan.get("project_id") != project.get("id") or plan.get("blueprint_id") != blueprint.get(
        "id"
    ):
        raise ValueError("Construction plan project or blueprint identity mismatch.")
    if plan.get("blueprint_fingerprint") != blueprint.get("fingerprint"):
        raise ValueError("Construction plan fingerprint mismatch.")
    if plan.get("schema_version") != blueprint.get("schema_version"):
        raise ValueError("Construction plan schema version mismatch.")

    expected_plan_id = f"project:{project['id']}:{blueprint['id']}-{blueprint['fingerprint'][:12]}"
    if plan.get("id") != expected_plan_id:
        raise ValueError("Construction plan ID mismatch.")

    steps = plan.get("steps")
    if not isinstance(steps, list):
        raise ValueError("Construction plan steps must be a list.")
    step_ids = [step.get("id") for step in steps if isinstance(step, dict)]
    if len(step_ids) != len(steps) or len(step_ids) != len(set(step_ids)):
        raise ValueError("Construction plan contains malformed or duplicate steps.")

    step_fields = {
        "id",
        "title",
        "domain",
        "target_id",
        "description",
        "artifact_type",
        "dependencies",
        "input_fingerprint",
    }
    for step in steps:
        if set(step) != step_fields:
            raise ValueError("Construction plan step has missing or unsupported fields.")
        fingerprint = step.get("input_fingerprint")
        if not isinstance(fingerprint, str) or not HEX_256.fullmatch(fingerprint):
            raise ValueError("Construction plan step input fingerprint is invalid.")

    known = set(step_ids)
    foundation_id = f"world:{blueprint['id']}:foundation"
    integration_id = f"world:{blueprint['id']}:integration"
    expected_dependencies = {foundation_id: []}
    for region_id in sorted(region_ids):
        terrain_id = f"region:{blueprint['id']}:{region_id}:terrain"
        environment_id = f"region:{blueprint['id']}:{region_id}:environment"
        expected_dependencies[terrain_id] = [foundation_id]
        expected_dependencies[environment_id] = [terrain_id]
    expected_dependencies[integration_id] = [
        f"region:{blueprint['id']}:{region_id}:environment" for region_id in sorted(region_ids)
    ] or [foundation_id]

    if set(step_ids) != set(expected_dependencies):
        raise ValueError("Construction plan steps do not match the blueprint region set.")

    for step in steps:
        dependencies = step.get("dependencies")
        if not isinstance(dependencies, list) or any(dep not in known for dep in dependencies):
            raise ValueError("Construction plan contains an invalid dependency reference.")
        if dependencies != expected_dependencies[step["id"]]:
            raise ValueError("Construction plan dependency relationships are inconsistent.")

        step_id = step["id"]
        if step_id == foundation_id:
            expected_domain = "world"
            expected_target = blueprint["id"]
            expected_type = "world-foundation-specification"
        elif step_id == integration_id:
            expected_domain = "integration"
            expected_target = blueprint["id"]
            expected_type = "world-construction-manifest"
        elif step_id.endswith(":terrain"):
            expected_domain = "terrain"
            expected_target = step_id.split(":")[2]
            expected_type = "terrain-specification"
        else:
            expected_domain = "environment"
            expected_target = step_id.split(":")[2]
            expected_type = "region-environment-specification"

        actual_metadata = (
            step.get("domain"),
            step.get("target_id"),
            step.get("artifact_type"),
        )
        expected_metadata = (expected_domain, expected_target, expected_type)
        if actual_metadata != expected_metadata:
            raise ValueError("Construction plan step metadata is inconsistent.")

    if (
        spatial.get("preview_layout") != LAYOUT
        or spatial.get("preview_is_authoritative_geography") is not False
    ):
        raise ValueError(
            "Unsupported or authoritative spatial layout is not accepted by this importer."
        )
    if (
        spatial.get("source_geometry_available") is not False
        or spatial.get("source_coordinates_available") is not False
    ):
        raise ValueError("This importer only accepts the explicitly schematic spatial contract.")

    identity_payload = {
        key: value for key, value in document.items() if key not in {"export_id", "created_at"}
    }
    if digest(identity_payload) != document["export_id"]:
        raise ValueError("Export identity does not match exchange contents.")
    return document
