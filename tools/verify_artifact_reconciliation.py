"""Verify artifact reuse across three construction-plan generations.

This test uses an isolated SQLite workspace and the public WCE APIs.
It does not modify the normal WCE workspace or production source files.
"""

from __future__ import annotations

import hashlib
import json
import sqlite3
from pathlib import Path
from typing import Any

import yaml

from worldengine.artifacts import ArtifactStore
from worldengine.blueprints import load_blueprint
from worldengine.construction import ConstructionManager
from worldengine.planning import plan_blueprint
from worldengine.tasks import TaskStore
from worldengine.validation import ValidationContract

REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
TEST_ROOT = REPOSITORY_ROOT / ".wce" / "artifact-verification"
BLUEPRINT_ROOT = TEST_ROOT / "blueprints"
DATABASE_PATH = TEST_ROOT / "workspace" / "state" / "tasks.sqlite3"

BLUEPRINT_ID = "wce-artifact-verification"
REGION_ID = "central-plains"
STEP_ID = f"region:{BLUEPRINT_ID}:{REGION_ID}:terrain"


def make_region(
    region_id: str,
    name: str,
    biome: str,
    minimum: int,
    maximum: int,
) -> dict[str, Any]:
    return {
        "id": region_id,
        "name": name,
        "biome": biome,
        "description": f"Verification region: {name}.",
        "elevation_min_m": minimum,
        "elevation_max_m": maximum,
        "metadata": {"verification_test": True},
    }


def make_blueprint(regions: list[dict[str, Any]]) -> dict[str, Any]:
    """Build a blueprint with stable world-level and Central Plains inputs."""

    return {
        "schema_version": "1.0",
        "id": BLUEPRINT_ID,
        "name": "WCE Artifact Verification World",
        "description": "Isolated artifact reconciliation verification.",
        "units": "metric",
        "regions": regions,
        "rules": {
            "verification_test": True,
            "gravity_m_s2": 9.81,
        },
        "metadata": {
            "authoring_status": "verification",
            "canon_status": "non_canonical",
        },
    }


def write_blueprints() -> dict[str, Path]:
    """Write the three isolated blueprint generations."""

    central_plains = make_region(
        REGION_ID,
        "Central Plains",
        "grassland",
        100,
        700,
    )

    northern_highlands = make_region(
        "northern-highlands",
        "Northern Highlands",
        "alpine",
        800,
        3200,
    )

    eastern_woodlands = make_region(
        "eastern-woodlands",
        "Eastern Woodlands",
        "temperate-forest",
        150,
        900,
    )

    generations = {
        "A": [central_plains],
        "B": [central_plains, northern_highlands],
        "C": [central_plains, northern_highlands, eastern_woodlands],
    }

    BLUEPRINT_ROOT.mkdir(parents=True, exist_ok=True)

    paths: dict[str, Path] = {}

    for generation, regions in generations.items():
        path = BLUEPRINT_ROOT / f"blueprint-{generation}.yaml"
        path.write_text(
            yaml.safe_dump(
                make_blueprint(regions),
                sort_keys=False,
                allow_unicode=True,
            ),
            encoding="utf-8",
        )
        paths[generation] = path

    return paths


def require(condition: bool, message: str) -> None:
    if not condition:
        raise AssertionError(message)


def inspect_database() -> None:
    """Run read-only integrity and association checks."""

    connection = sqlite3.connect(DATABASE_PATH)

    try:
        integrity = connection.execute("PRAGMA integrity_check").fetchone()[0]

        foreign_key_errors = connection.execute("PRAGMA foreign_key_check").fetchall()

        require(integrity == "ok", f"SQLite integrity check failed: {integrity}")
        require(
            not foreign_key_errors,
            f"SQLite foreign-key errors found: {foreign_key_errors}",
        )

        plan_count = connection.execute("SELECT COUNT(*) FROM construction_plans").fetchone()[0]

        reconciliation_count = connection.execute(
            "SELECT COUNT(*) FROM construction_reconciliations"
        ).fetchone()[0]

        artifact_count = connection.execute("SELECT COUNT(*) FROM artifacts").fetchone()[0]

        association_count = connection.execute(
            "SELECT COUNT(*) FROM construction_plan_artifacts"
        ).fetchone()[0]

        print("\n========== DATABASE VERIFICATION ==========")
        print(f"SQLite integrity:          {integrity}")
        print(f"Foreign-key errors:        {len(foreign_key_errors)}")
        print(f"Construction plans:        {plan_count}")
        print(f"Reconciliation records:    {reconciliation_count}")
        print(f"Artifacts:                 {artifact_count}")
        print(f"Artifact associations:     {association_count}")

        require(plan_count == 3, "Expected exactly three construction plans.")
        require(
            reconciliation_count == 2,
            "Expected exactly two reconciliation records.",
        )
        require(artifact_count == 1, "Expected exactly one artifact.")
        require(
            association_count == 2,
            "Expected exactly two inherited plan associations.",
        )

    finally:
        connection.close()


def main() -> int:
    print("WCE artifact reconciliation verification")
    print("=========================================")

    if not REPOSITORY_ROOT.is_dir():
        raise RuntimeError("Unable to locate the repository root.")

    if DATABASE_PATH.exists():
        print("\nREFUSING TO OVERWRITE AN EXISTING TEST DATABASE:")
        print(DATABASE_PATH)
        print(
            "\nInspect or preserve that database before deciding whether to remove or archive it."
        )
        return 2

    paths = write_blueprints()

    DATABASE_PATH.parent.mkdir(parents=True, exist_ok=True)

    task_store = TaskStore(DATABASE_PATH)
    artifact_store = ArtifactStore(DATABASE_PATH)
    manager = ConstructionManager(
        task_store,
        artifact_store=artifact_store,
    )

    print(f"\nIsolated database: {DATABASE_PATH}")
    print(f"Test blueprints:   {BLUEPRINT_ROOT}")

    # ---------------------------------------------------------
    # Plan A: import the initial blueprint and register artifact.
    # ---------------------------------------------------------

    blueprint_a = load_blueprint(paths["A"])
    plan_a = plan_blueprint(blueprint_a)

    manager.import_plan(plan_a)

    step_a = plan_a.step(STEP_ID)

    require(
        step_a.artifact_type == "terrain-specification",
        "Unexpected artifact type for the Central Plains terrain step.",
    )

    artifact_payload = {
        "schema_version": "1.0",
        "region_id": REGION_ID,
        "region_name": "Central Plains",
        "biome": "grassland",
        "elevation_min_m": 100,
        "elevation_max_m": 700,
    }

    payload_bytes = json.dumps(
        artifact_payload,
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")

    artifact = artifact_store.register_artifact(
        plan_id=plan_a.id,
        step_id=STEP_ID,
        artifact_type=step_a.artifact_type,
        relative_path="terrain/central-plains.json",
        source_fingerprint=step_a.input_fingerprint,
        sha256_digest=hashlib.sha256(payload_bytes).hexdigest(),
        media_type="application/json",
        provenance={
            "source": "wce-artifact-reconciliation-verification",
            "generation": "A",
            "original_plan_id": plan_a.id,
            "original_step_id": STEP_ID,
        },
        metadata={
            "verification_test": True,
            "region_id": REGION_ID,
        },
    )

    contract = ValidationContract(
        id="terrain-specification-verification-v1",
        artifact_type="terrain-specification",
        required_fields=(
            "schema_version",
            "region_id",
            "biome",
            "elevation_min_m",
            "elevation_max_m",
        ),
        field_types={
            "schema_version": "string",
            "region_id": "string",
            "biome": "string",
            "elevation_min_m": "integer",
            "elevation_max_m": "integer",
        },
        numeric_ranges={
            "elevation_min_m": (0, None),
            "elevation_max_m": (0, None),
        },
        non_empty_strings=(
            "schema_version",
            "region_id",
            "biome",
        ),
    )

    validation = artifact_store.validate_artifact(
        artifact.id,
        artifact_payload,
        contract,
    )

    require(validation.passed, "Initial artifact validation failed.")

    artifact_after_validation = artifact_store.get_artifact(artifact.id)

    require(
        artifact_after_validation.status == "validated",
        "Artifact did not enter the validated state.",
    )

    print("\n========== PLAN A ==========")
    print(f"Plan ID:             {plan_a.id}")
    print(f"Blueprint regions:   {len(blueprint_a.regions)}")
    print(f"Artifact ID:         {artifact.id}")
    print(f"Original step:       {artifact.step_id}")
    print(f"Original fingerprint:{artifact.source_fingerprint}")
    print(f"Validation passed:   {validation.passed}")
    print(f"Artifact status:     {artifact_after_validation.status}")

    # ---------------------------------------------------------
    # Plan B: add a region and reconcile A -> B.
    # ---------------------------------------------------------

    blueprint_b = load_blueprint(paths["B"])
    plan_b = plan_blueprint(blueprint_b)

    require(
        plan_a.step(STEP_ID).input_fingerprint == plan_b.step(STEP_ID).input_fingerprint,
        "Central Plains fingerprint unexpectedly changed from A to B.",
    )

    result_ab = manager.reconcile_plans(plan_a, plan_b)

    associations_b = manager.get_plan_artifact_ids(plan_b.id)

    require(
        artifact.id in associations_b.get(STEP_ID, []),
        "Plan B did not inherit the Central Plains artifact.",
    )
    require(
        result_ab.artifacts_reused == 1,
        "A-to-B reconciliation did not report exactly one reused artifact.",
    )

    print("\n========== PLAN A -> PLAN B ==========")
    print(f"Plan B ID:           {plan_b.id}")
    print(f"Blueprint regions:   {len(blueprint_b.regions)}")
    print(f"Artifacts reused:    {result_ab.artifacts_reused}")
    print(f"Artifact association:{associations_b.get(STEP_ID, [])}")

    # ---------------------------------------------------------
    # Plan C: add another region and reconcile B -> C.
    # ---------------------------------------------------------

    blueprint_c = load_blueprint(paths["C"])
    plan_c = plan_blueprint(blueprint_c)

    require(
        plan_b.step(STEP_ID).input_fingerprint == plan_c.step(STEP_ID).input_fingerprint,
        "Central Plains fingerprint unexpectedly changed from B to C.",
    )

    result_bc = manager.reconcile_plans(plan_b, plan_c)

    associations_c = manager.get_plan_artifact_ids(plan_c.id)

    require(
        artifact.id in associations_c.get(STEP_ID, []),
        "Plan C did not inherit the original Plan A artifact.",
    )
    require(
        result_bc.artifacts_reused == 1,
        "B-to-C reconciliation did not report exactly one reused artifact.",
    )

    print("\n========== PLAN B -> PLAN C ==========")
    print(f"Plan C ID:           {plan_c.id}")
    print(f"Blueprint regions:   {len(blueprint_c.regions)}")
    print(f"Artifacts reused:    {result_bc.artifacts_reused}")
    print(f"Artifact association:{associations_c.get(STEP_ID, [])}")

    # ---------------------------------------------------------
    # Final provenance, lifecycle, and history verification.
    # ---------------------------------------------------------

    final_artifact = artifact_store.get_artifact(artifact.id)
    validation_history = artifact_store.validation_history(artifact.id)

    require(
        final_artifact.plan_id == plan_a.id,
        "Artifact original plan ownership was unexpectedly changed.",
    )
    require(
        final_artifact.step_id == STEP_ID,
        "Artifact original step ownership was unexpectedly changed.",
    )
    require(
        final_artifact.source_fingerprint == plan_a.step(STEP_ID).input_fingerprint,
        "Artifact source fingerprint was unexpectedly changed.",
    )
    require(
        final_artifact.status == "validated",
        f"Unexpected final artifact status: {final_artifact.status}",
    )
    require(
        len(validation_history) == 1 and validation_history[0].passed,
        "Artifact validation history was not preserved as expected.",
    )
    require(
        final_artifact.provenance["original_plan_id"] == plan_a.id,
        "Original provenance was unexpectedly changed.",
    )

    inspect_database()

    print("\n========== FINAL ARTIFACT ==========")
    print(f"Artifact ID:          {final_artifact.id}")
    print(f"Original owner:       {final_artifact.plan_id}")
    print(f"Original step:        {final_artifact.step_id}")
    print(f"Final status:         {final_artifact.status}")
    print(f"Validation attempts:  {len(validation_history)}")
    print(f"Plan B association:   {associations_b[STEP_ID]}")
    print(f"Plan C association:   {associations_c[STEP_ID]}")
    print("Provenance preserved: YES")
    print("Fingerprint preserved:YES")

    print("\nPASS: A → B → C artifact reconciliation verified.")
    print("The original artifact was reused without changing its ownership.")

    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"\nFAIL: {type(exc).__name__}: {exc}")
        raise
