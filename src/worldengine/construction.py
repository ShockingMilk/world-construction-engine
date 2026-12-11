"""Manage construction plans, task associations, and blueprint reconciliation."""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from worldengine.artifacts import ArtifactStore
from worldengine.planning import ConstructionPlan, PlanStep
from worldengine.tasks import ConstructionTask, TaskStore


def _timestamp() -> str:
    return datetime.now(UTC).isoformat()


def _json_dump(value: Any) -> str:
    return json.dumps(
        value,
        sort_keys=True,
        ensure_ascii=False,
        allow_nan=False,
    )


@dataclass(frozen=True)
class PlanImportResult:
    """Summary of a construction plan imported into the task store."""

    plan_id: str
    blueprint_id: str
    blueprint_fingerprint: str
    tasks_created: int
    tasks_reused: int
    task_ids: dict[str, str]

    @property
    def task_count(self) -> int:
        return len(self.task_ids)


@dataclass(frozen=True)
class ReconciliationResult:
    """Summary of reconciling one construction plan against another."""

    old_plan_id: str
    new_plan_id: str
    blueprint_id: str
    blueprint_fingerprint: str
    tasks_created: int
    tasks_reused: int
    artifacts_reused: int
    artifacts_marked_stale: int
    affected_step_ids: tuple[str, ...]
    obsolete_step_ids: tuple[str, ...]
    task_ids: dict[str, str]
    artifact_ids: dict[str, tuple[str, ...]]

    @property
    def task_count(self) -> int:
        return len(self.task_ids)

    def to_dict(self) -> dict[str, Any]:
        """Return a JSON-compatible representation."""

        return {
            "old_plan_id": self.old_plan_id,
            "new_plan_id": self.new_plan_id,
            "blueprint_id": self.blueprint_id,
            "blueprint_fingerprint": self.blueprint_fingerprint,
            "tasks_created": self.tasks_created,
            "tasks_reused": self.tasks_reused,
            "task_count": self.task_count,
            "artifacts_reused": self.artifacts_reused,
            "artifacts_marked_stale": self.artifacts_marked_stale,
            "affected_step_ids": list(self.affected_step_ids),
            "obsolete_step_ids": list(self.obsolete_step_ids),
            "task_ids": self.task_ids,
            "artifact_ids": {step_id: list(ids) for step_id, ids in self.artifact_ids.items()},
        }


class ConstructionManager:
    """Manage construction plans and their persistent execution records.

    TaskStore remains authoritative for task status, dependencies, and
    checkpoints. ArtifactStore remains authoritative for artifact status
    and validation history.

    A task may be associated with multiple plan versions. Its original
    payload and provenance are never rewritten merely because a later
    plan reuses it.

    An artifact also retains its original ownership and provenance. The
    construction_plan_artifacts table records subsequent plan versions
    that reuse that artifact. This allows artifacts to remain discoverable
    across multiple generations of blueprint reconciliation.
    """

    REUSABLE_ARTIFACT_STATUSES = frozenset(
        {
            "registered",
            "validated",
            "approved",
        }
    )

    def __init__(
        self,
        task_store: TaskStore,
        artifact_store: ArtifactStore | None = None,
    ) -> None:
        self.task_store = task_store
        self.database_path = Path(task_store.database_path)
        self.artifact_store = artifact_store or ArtifactStore(self.database_path)
        self._initialize_database()

    @contextmanager
    def _connection(self) -> Iterator[sqlite3.Connection]:
        """Provide a transaction-scoped SQLite connection."""

        connection = sqlite3.connect(self.database_path)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")

        try:
            yield connection
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    @staticmethod
    def _table_exists(
        connection: sqlite3.Connection,
        table_name: str,
    ) -> bool:
        row = connection.execute(
            """
            SELECT name
            FROM sqlite_master
            WHERE type = 'table' AND name = ?
            """,
            (table_name,),
        ).fetchone()

        return row is not None

    @staticmethod
    def _view_exists(
        connection: sqlite3.Connection,
        view_name: str,
    ) -> bool:
        row = connection.execute(
            """
            SELECT name
            FROM sqlite_master
            WHERE type = 'view' AND name = ?
            """,
            (view_name,),
        ).fetchone()

        return row is not None

    def _initialize_database(self) -> None:
        """Create current tables and migrate existing plan associations."""

        with self._connection() as connection:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS construction_plans (
                    plan_id TEXT PRIMARY KEY,
                    blueprint_id TEXT NOT NULL,
                    blueprint_fingerprint TEXT NOT NULL,
                    schema_version TEXT NOT NULL,
                    imported_at TEXT NOT NULL
                )
                """
            )

            columns = {
                row["name"]
                for row in connection.execute("PRAGMA table_info(construction_plans)").fetchall()
            }

            if "blueprint_name" not in columns:
                connection.execute(
                    """
                    ALTER TABLE construction_plans
                    ADD COLUMN blueprint_name TEXT NOT NULL DEFAULT ''
                    """
                )

            if "plan_json" not in columns:
                connection.execute(
                    """
                    ALTER TABLE construction_plans
                    ADD COLUMN plan_json TEXT NOT NULL DEFAULT '{}'
                    """
                )

            if "project_id" not in columns:
                connection.execute(
                    """
                    ALTER TABLE construction_plans
                    ADD COLUMN project_id TEXT
                    """
                )

            connection.executescript(
                """
                CREATE TABLE IF NOT EXISTS construction_plan_task_links (
                    plan_id TEXT NOT NULL,
                    step_id TEXT NOT NULL,
                    task_id TEXT NOT NULL,
                    PRIMARY KEY (plan_id, step_id),
                    FOREIGN KEY (plan_id)
                        REFERENCES construction_plans(plan_id)
                        ON DELETE CASCADE,
                    FOREIGN KEY (task_id)
                        REFERENCES tasks(id)
                        ON DELETE CASCADE
                );

                CREATE INDEX IF NOT EXISTS idx_construction_plan_task_links
                    ON construction_plan_task_links(plan_id);

                CREATE INDEX IF NOT EXISTS idx_construction_plan_task_links_task
                    ON construction_plan_task_links(task_id);

                CREATE TABLE IF NOT EXISTS construction_plan_artifacts (
                    plan_id TEXT NOT NULL,
                    step_id TEXT NOT NULL,
                    artifact_id TEXT NOT NULL,
                    PRIMARY KEY (plan_id, step_id, artifact_id),
                    FOREIGN KEY (plan_id)
                        REFERENCES construction_plans(plan_id)
                        ON DELETE CASCADE,
                    FOREIGN KEY (artifact_id)
                        REFERENCES artifacts(id)
                        ON DELETE CASCADE
                );

                CREATE INDEX IF NOT EXISTS idx_construction_plan_artifacts
                    ON construction_plan_artifacts(plan_id, step_id);

                CREATE TABLE IF NOT EXISTS construction_reconciliations (
                    old_plan_id TEXT NOT NULL,
                    new_plan_id TEXT NOT NULL,
                    reconciled_at TEXT NOT NULL,
                    summary_json TEXT NOT NULL,
                    PRIMARY KEY (old_plan_id, new_plan_id),
                    FOREIGN KEY (old_plan_id)
                        REFERENCES construction_plans(plan_id)
                        ON DELETE CASCADE,
                    FOREIGN KEY (new_plan_id)
                        REFERENCES construction_plans(plan_id)
                        ON DELETE CASCADE
                );

                CREATE INDEX IF NOT EXISTS idx_construction_reconciliations_new
                    ON construction_reconciliations(new_plan_id);
                """
            )

            # Migrate associations created by the original schema.
            # Keep an existing legacy table intact for compatibility.
            if self._table_exists(connection, "construction_plan_tasks"):
                connection.execute(
                    """
                    INSERT OR IGNORE INTO construction_plan_task_links (
                        plan_id,
                        step_id,
                        task_id
                    )
                    SELECT plan_id, step_id, task_id
                    FROM construction_plan_tasks
                    """
                )

                # If legacy rows are deleted directly, remove the matching
                # authoritative link as well.
                connection.execute(
                    """
                    CREATE TRIGGER IF NOT EXISTS
                        construction_plan_tasks_delete_link
                    AFTER DELETE ON construction_plan_tasks
                    BEGIN
                        DELETE FROM construction_plan_task_links
                        WHERE plan_id = OLD.plan_id
                          AND step_id = OLD.step_id
                          AND task_id = OLD.task_id;
                    END;
                    """
                )

            elif not self._view_exists(
                connection,
                "construction_plan_tasks",
            ):
                # New databases expose the old table name as a compatibility
                # view. The new link table remains the sole source of truth.
                connection.execute(
                    """
                    CREATE VIEW construction_plan_tasks AS
                    SELECT plan_id, step_id, task_id
                    FROM construction_plan_task_links
                    """
                )

                connection.execute(
                    """
                    CREATE TRIGGER construction_plan_tasks_delete_link
                    INSTEAD OF DELETE ON construction_plan_tasks
                    BEGIN
                        DELETE FROM construction_plan_task_links
                        WHERE plan_id = OLD.plan_id
                          AND step_id = OLD.step_id
                          AND task_id = OLD.task_id;
                    END;
                    """
                )

    @staticmethod
    def _ordered_steps(plan: ConstructionPlan) -> list[PlanStep]:
        """Return plan steps in dependency-safe order."""

        steps = {step.id: step for step in plan.steps}

        if len(steps) != len(plan.steps):
            raise ValueError("Construction plan contains duplicate step IDs.")

        for step in plan.steps:
            unknown = set(step.dependencies) - set(steps)

            if unknown:
                raise ValueError(
                    f"Step {step.id!r} has unknown dependencies: {', '.join(sorted(unknown))}"
                )

            if step.id in step.dependencies:
                raise ValueError(f"Step {step.id!r} cannot depend on itself.")

        completed: set[str] = set()
        ordered: list[PlanStep] = []

        while len(ordered) < len(plan.steps):
            ready = [
                step
                for step in plan.steps
                if step.id not in completed and set(step.dependencies).issubset(completed)
            ]

            if not ready:
                raise ValueError("Construction plan contains a dependency cycle.")

            for step in ready:
                ordered.append(step)
                completed.add(step.id)

        return ordered

    def _existing_plan(self, plan: ConstructionPlan) -> bool:
        """Validate an existing plan record and report whether it exists."""

        with self._connection() as connection:
            row = connection.execute(
                """
                SELECT
                    blueprint_id,
                    blueprint_fingerprint,
                    schema_version,
                    project_id
                FROM construction_plans
                WHERE plan_id = ?
                """,
                (plan.id,),
            ).fetchone()

        if row is None:
            return False

        expected = (
            plan.blueprint_id,
            plan.blueprint_fingerprint,
            plan.schema_version,
            plan.project_id,
        )
        actual = (
            row["blueprint_id"],
            row["blueprint_fingerprint"],
            row["schema_version"],
            row["project_id"],
        )

        if actual != expected:
            raise ValueError(
                "The existing plan ID is associated with different blueprint data "
                "or project data. Refusing to reuse its records."
            )

        return True

    def _record_plan(self, plan: ConstructionPlan) -> None:
        """Persist plan-level metadata and its complete serialized form."""

        self._existing_plan(plan)

        plan_data = plan.to_dict()
        plan_data["steps"] = [step.to_dict() for step in plan.steps]

        with self._connection() as connection:
            connection.execute(
                """
                INSERT INTO construction_plans (
                    plan_id,
                    blueprint_id,
                    blueprint_fingerprint,
                    schema_version,
                    imported_at,
                    blueprint_name,
                    plan_json,
                    project_id
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(plan_id) DO UPDATE SET
                    blueprint_name = excluded.blueprint_name,
                    plan_json = excluded.plan_json,
                    project_id = excluded.project_id
                """,
                (
                    plan.id,
                    plan.blueprint_id,
                    plan.blueprint_fingerprint,
                    plan.schema_version,
                    _timestamp(),
                    plan.blueprint_name,
                    _json_dump(plan_data),
                    plan.project_id,
                ),
            )

    def get_plan_metadata(self, plan_id: str) -> dict[str, Any]:
        """Return the persisted plan-level metadata."""

        with self._connection() as connection:
            row = connection.execute(
                """
                SELECT *
                FROM construction_plans
                WHERE plan_id = ?
                """,
                (plan_id,),
            ).fetchone()

        if row is None:
            raise KeyError(f"Unknown construction plan: {plan_id}")

        plan_data = json.loads(row["plan_json"])

        return {
            "plan_id": row["plan_id"],
            "blueprint_id": row["blueprint_id"],
            "blueprint_name": row["blueprint_name"],
            "blueprint_fingerprint": row["blueprint_fingerprint"],
            "schema_version": row["schema_version"],
            "imported_at": row["imported_at"],
            "plan": plan_data,
            "project_id": row["project_id"],
        }

    def _mapped_task_id(
        self,
        plan_id: str,
        step_id: str,
    ) -> str | None:
        """Return the task ID associated with a plan step."""

        with self._connection() as connection:
            row = connection.execute(
                """
                SELECT task_id
                FROM construction_plan_task_links
                WHERE plan_id = ? AND step_id = ?
                """,
                (plan_id, step_id),
            ).fetchone()

        return None if row is None else str(row["task_id"])

    def _save_mapping(
        self,
        plan_id: str,
        step_id: str,
        task_id: str,
    ) -> None:
        """Associate a plan step with a task without replacing history."""

        with self._connection() as connection:
            existing = connection.execute(
                """
                SELECT task_id
                FROM construction_plan_task_links
                WHERE plan_id = ? AND step_id = ?
                """,
                (plan_id, step_id),
            ).fetchone()

            if existing is not None:
                if existing["task_id"] != task_id:
                    raise ValueError(
                        f"Plan step {step_id!r} is already associated with a different task."
                    )
                return

            connection.execute(
                """
                INSERT INTO construction_plan_task_links (
                    plan_id,
                    step_id,
                    task_id
                )
                VALUES (?, ?, ?)
                """,
                (plan_id, step_id, task_id),
            )

    def _find_recoverable_task(
        self,
        plan_id: str,
        step_id: str,
    ) -> ConstructionTask | None:
        """Recover a task created before its mapping was persisted."""

        for task in self.task_store.list_tasks():
            identity = task.payload.get("construction")

            if not isinstance(identity, dict):
                continue

            if identity.get("plan_id") == plan_id and identity.get("step_id") == step_id:
                return task

        return None

    @staticmethod
    def _task_payload(
        plan: ConstructionPlan,
        step: PlanStep,
    ) -> dict[str, Any]:
        """Build traceable task metadata from a plan step."""

        return {
            "construction": {
                "plan_id": plan.id,
                "blueprint_id": plan.blueprint_id,
                "blueprint_fingerprint": plan.blueprint_fingerprint,
                "schema_version": plan.schema_version,
                "step_id": step.id,
                "domain": step.domain,
                "target_id": step.target_id,
                "artifact_type": step.artifact_type,
                "input_fingerprint": step.input_fingerprint,
                "project_id": plan.project_id,
            }
        }

    def _create_task(
        self,
        plan: ConstructionPlan,
        step: PlanStep,
        task_ids: dict[str, str],
    ) -> ConstructionTask:
        """Create one task with dependencies resolved to persistent IDs."""

        dependency_task_ids = [task_ids[dependency_id] for dependency_id in step.dependencies]

        return self.task_store.create_task(
            name=step.title,
            description=step.description,
            payload=self._task_payload(plan, step),
            dependencies=dependency_task_ids,
        )

    def import_plan(
        self,
        plan: ConstructionPlan,
    ) -> PlanImportResult:
        """Import a plan, reusing existing mappings when possible."""

        ordered_steps = self._ordered_steps(plan)
        self._record_plan(plan)

        task_ids: dict[str, str] = {}
        tasks_created = 0
        tasks_reused = 0

        for step in ordered_steps:
            mapped_task_id = self._mapped_task_id(plan.id, step.id)

            if mapped_task_id is not None:
                task = self.task_store.get_task(mapped_task_id)
                task_ids[step.id] = task.id
                tasks_reused += 1
                continue

            recovered_task = self._find_recoverable_task(
                plan.id,
                step.id,
            )

            if recovered_task is not None:
                task = recovered_task
                tasks_reused += 1
            else:
                task = self._create_task(
                    plan,
                    step,
                    task_ids,
                )
                tasks_created += 1

            self._save_mapping(plan.id, step.id, task.id)
            task_ids[step.id] = task.id

        return PlanImportResult(
            plan_id=plan.id,
            blueprint_id=plan.blueprint_id,
            blueprint_fingerprint=plan.blueprint_fingerprint,
            tasks_created=tasks_created,
            tasks_reused=tasks_reused,
            task_ids=task_ids,
        )

    def get_plan_task_ids(self, plan_id: str) -> dict[str, str]:
        """Return the persisted step-to-task mapping for a plan."""

        self.get_plan_metadata(plan_id)

        with self._connection() as connection:
            rows = connection.execute(
                """
                SELECT step_id, task_id
                FROM construction_plan_task_links
                WHERE plan_id = ?
                ORDER BY step_id
                """,
                (plan_id,),
            ).fetchall()

        return {str(row["step_id"]): str(row["task_id"]) for row in rows}

    def get_plan_tasks(
        self,
        plan_id: str,
    ) -> list[ConstructionTask]:
        """Return all currently mapped tasks for a construction plan."""

        task_ids = self.get_plan_task_ids(plan_id)

        return [self.task_store.get_task(task_ids[step_id]) for step_id in sorted(task_ids)]

    def _link_artifact(
        self,
        plan_id: str,
        step_id: str,
        artifact_id: str,
    ) -> bool:
        """Validate and associate an artifact with a plan version.

        The artifact's original plan_id is deliberately not rewritten.
        A later plan version may reference the artifact as long as the
        step identity, artifact type, and source fingerprint still match.

        Returns True when a new association is created and False when the
        exact association already exists.
        """

        plan_metadata = self.get_plan_metadata(plan_id)
        plan_steps = plan_metadata["plan"].get("steps", [])

        matching_step = next(
            (step for step in plan_steps if isinstance(step, dict) and step.get("id") == step_id),
            None,
        )

        if matching_step is None:
            raise ValueError(f"Cannot associate artifact with unknown plan step: {step_id!r}.")

        artifact = self.artifact_store.get_artifact(artifact_id)

        if artifact.step_id != step_id:
            raise ValueError(
                f"Artifact step identity does not match the requested plan step {step_id!r}."
            )

        if artifact.artifact_type != matching_step.get("artifact_type"):
            raise ValueError(f"Artifact type does not match the requested plan step {step_id!r}.")

        if artifact.source_fingerprint != matching_step.get("input_fingerprint"):
            raise ValueError(
                f"Artifact source fingerprint does not match the requested plan step {step_id!r}."
            )

        if artifact.status not in self.REUSABLE_ARTIFACT_STATUSES:
            raise ValueError(
                "Only registered, validated, or approved artifacts can "
                "be associated with a plan step."
            )

        with self._connection() as connection:
            existing = connection.execute(
                """
                SELECT artifact_id
                FROM construction_plan_artifacts
                WHERE plan_id = ?
                  AND step_id = ?
                  AND artifact_id = ?
                """,
                (plan_id, step_id, artifact_id),
            ).fetchone()

            if existing is not None:
                return False

            connection.execute(
                """
                INSERT INTO construction_plan_artifacts (
                    plan_id,
                    step_id,
                    artifact_id
                )
                VALUES (?, ?, ?)
                """,
                (plan_id, step_id, artifact_id),
            )

        return True

    def get_plan_artifact_ids(
        self,
        plan_id: str,
    ) -> dict[str, list[str]]:
        """Return artifact associations grouped by plan step."""

        self.get_plan_metadata(plan_id)

        with self._connection() as connection:
            rows = connection.execute(
                """
                SELECT step_id, artifact_id
                FROM construction_plan_artifacts
                WHERE plan_id = ?
                ORDER BY step_id, artifact_id
                """,
                (plan_id,),
            ).fetchall()

        result: dict[str, list[str]] = {}

        for row in rows:
            result.setdefault(
                str(row["step_id"]),
                [],
            ).append(str(row["artifact_id"]))

        return result

    def _artifacts_for_plan(
        self,
        plan_id: str,
    ) -> list[tuple[str, Any]]:
        """Return artifacts owned by or associated with a plan.

        ArtifactStore's plan_id records original artifact ownership.
        construction_plan_artifacts records later plan-version reuse.

        Both sources are necessary: an artifact originally created under
        Plan A may be associated with Plan B and then reused by Plan C.
        """

        self.get_plan_metadata(plan_id)

        artifacts_by_id: dict[str, tuple[str, Any]] = {}

        # Include artifacts originally registered against this plan.
        for artifact in self.artifact_store.list_artifacts(plan_id=plan_id):
            artifacts_by_id[artifact.id] = (
                artifact.step_id,
                artifact,
            )

        # Include artifacts inherited through prior plan associations.
        associations = self.get_plan_artifact_ids(plan_id)

        for step_id, artifact_ids in associations.items():
            for artifact_id in artifact_ids:
                artifact = artifacts_by_id.get(artifact_id)

                if artifact is None:
                    record = self.artifact_store.get_artifact(artifact_id)
                    artifact = (step_id, record)
                    artifacts_by_id[artifact_id] = artifact
                elif artifact[0] != step_id:
                    raise ValueError(
                        "Artifact is associated with multiple plan steps "
                        f"or has inconsistent association data: {artifact_id!r}."
                    )

                if artifact[1].step_id != step_id:
                    raise ValueError(
                        "Artifact association step does not match the "
                        f"artifact's original step: {artifact_id!r}."
                    )

        return sorted(
            artifacts_by_id.values(),
            key=lambda item: (item[0], item[1].id),
        )

    @staticmethod
    def _step_can_be_reused(
        old_step: PlanStep | None,
        new_step: PlanStep,
    ) -> bool:
        """Check whether the construction inputs for a step are unchanged."""

        if old_step is None:
            return False

        return (
            old_step.input_fingerprint == new_step.input_fingerprint
            and old_step.domain == new_step.domain
            and old_step.target_id == new_step.target_id
            and old_step.artifact_type == new_step.artifact_type
            and old_step.title == new_step.title
            and old_step.description == new_step.description
        )

    def _task_can_be_reused(
        self,
        task: ConstructionTask,
        old_step: PlanStep,
        new_step: PlanStep,
        old_task_ids: dict[str, str],
        new_task_ids: dict[str, str],
        project_id: str | None,
    ) -> bool:
        """Verify task provenance, project ownership, and dependencies."""

        identity = task.payload.get("construction")

        if not isinstance(identity, dict):
            return False

        if (
            identity.get("step_id") != old_step.id
            or identity.get("input_fingerprint") != new_step.input_fingerprint
            or identity.get("artifact_type") != new_step.artifact_type
            or identity.get("domain") != new_step.domain
            or identity.get("target_id") != new_step.target_id
            or identity.get("project_id") != project_id
        ):
            return False

        expected_dependencies = {
            new_task_ids[dependency_id] for dependency_id in new_step.dependencies
        }

        old_dependency_ids = {
            old_task_ids[dependency_id]
            for dependency_id in old_step.dependencies
            if dependency_id in old_task_ids
        }

        actual_dependencies = set(self.task_store.dependencies(task.id))

        return (
            old_dependency_ids == expected_dependencies
            and actual_dependencies == expected_dependencies
        )

    def reconcile_plans(
        self,
        old_plan: ConstructionPlan,
        new_plan: ConstructionPlan,
    ) -> ReconciliationResult:
        """Reconcile a previously imported plan against a new blueprint plan.

        Unchanged tasks are associated with the new plan without changing
        their original provenance, status, dependencies, or checkpoints.

        Changed and newly introduced steps receive new tasks. Old tasks
        remain associated with the previous plan as historical records.

        Artifacts are discovered through both original ownership and
        inherited plan associations. They are reused only when their
        step, source fingerprint, type, and status still match the new
        plan. Incompatible artifacts are marked stale, never deleted.
        """
        if old_plan.project_id != new_plan.project_id:
            raise ValueError("Cannot reconcile plans belonging to different projects.")

        if old_plan.blueprint_id != new_plan.blueprint_id:
            raise ValueError("Cannot reconcile plans belonging to different blueprint IDs.")

        if not self._existing_plan(old_plan):
            raise KeyError(f"Old construction plan has not been imported: {old_plan.id}")

        old_steps = {step.id: step for step in old_plan.steps}
        new_steps = {step.id: step for step in new_plan.steps}

        old_task_ids = self.get_plan_task_ids(old_plan.id)

        # Complete any interrupted original import before reconciliation.
        if set(old_task_ids) != set(old_steps):
            self.import_plan(old_plan)
            old_task_ids = self.get_plan_task_ids(old_plan.id)

        ordered_steps = self._ordered_steps(new_plan)
        self._record_plan(new_plan)

        new_task_ids: dict[str, str] = {}
        reused_step_ids: set[str] = set()
        tasks_created = 0
        tasks_reused = 0

        for new_step in ordered_steps:
            existing_new_task_id = self._mapped_task_id(
                new_plan.id,
                new_step.id,
            )

            if existing_new_task_id is not None:
                task = self.task_store.get_task(existing_new_task_id)
                new_task_ids[new_step.id] = task.id
                reused_step_ids.add(new_step.id)
                tasks_reused += 1
                continue

            old_step = old_steps.get(new_step.id)
            old_task_id = old_task_ids.get(new_step.id)

            reusable = False

            if old_task_id is not None and self._step_can_be_reused(old_step, new_step):
                old_task = self.task_store.get_task(old_task_id)

                assert old_step is not None

                reusable = self._task_can_be_reused(
                    old_task,
                    old_step,
                    new_step,
                    old_task_ids,
                    new_task_ids,
                    old_plan.project_id,
                )

                if reusable:
                    task = old_task
                    reused_step_ids.add(new_step.id)
                    tasks_reused += 1

            if not reusable:
                task = self._create_task(
                    new_plan,
                    new_step,
                    new_task_ids,
                )
                tasks_created += 1

            self._save_mapping(
                new_plan.id,
                new_step.id,
                task.id,
            )
            new_task_ids[new_step.id] = task.id

        # Preserve existing associations if reconciliation is repeated.
        existing_artifact_links = self.get_plan_artifact_ids(new_plan.id)

        linked_artifact_pairs = {
            (step_id, artifact_id)
            for step_id, artifact_ids in existing_artifact_links.items()
            for artifact_id in artifact_ids
        }

        artifacts_reused = 0
        artifacts_marked_stale = 0

        new_artifact_ids: dict[str, list[str]] = {
            step_id: list(ids) for step_id, ids in existing_artifact_links.items()
        }

        # This includes artifacts originally owned by old_plan and artifacts
        # inherited by old_plan from earlier plan versions.
        old_artifacts = self._artifacts_for_plan(old_plan.id)

        for associated_step_id, artifact in old_artifacts:
            new_step = new_steps.get(associated_step_id)

            reusable = (
                new_step is not None
                and associated_step_id in reused_step_ids
                and artifact.step_id == associated_step_id
                and artifact.artifact_type == new_step.artifact_type
                and artifact.source_fingerprint == new_step.input_fingerprint
                and artifact.status in self.REUSABLE_ARTIFACT_STATUSES
            )

            if reusable:
                association = (
                    associated_step_id,
                    artifact.id,
                )

                if association not in linked_artifact_pairs:
                    self._link_artifact(
                        new_plan.id,
                        associated_step_id,
                        artifact.id,
                    )
                    linked_artifact_pairs.add(association)

                # Count each eligible artifact once per reconciliation,
                # including when its association already existed.
                artifacts_reused += 1

                ids = new_artifact_ids.setdefault(
                    associated_step_id,
                    [],
                )

                if artifact.id not in ids:
                    ids.append(artifact.id)

            elif artifact.status != "stale":
                self.artifact_store.mark_stale(artifact.id)
                artifacts_marked_stale += 1

        # Step-level impact is determined by comparing plan fingerprints
        # and the actual step inputs. This remains valid independently of
        # display-oriented changed-path reporting.
        affected_step_ids = tuple(
            sorted(
                step_id
                for step_id, step in new_steps.items()
                if (
                    step_id not in old_steps
                    or not self._step_can_be_reused(
                        old_steps.get(step_id),
                        step,
                    )
                    or step_id not in reused_step_ids
                )
            )
        )

        obsolete_step_ids = tuple(sorted(set(old_steps) - set(new_steps)))

        result = ReconciliationResult(
            old_plan_id=old_plan.id,
            new_plan_id=new_plan.id,
            blueprint_id=new_plan.blueprint_id,
            blueprint_fingerprint=new_plan.blueprint_fingerprint,
            tasks_created=tasks_created,
            tasks_reused=tasks_reused,
            artifacts_reused=artifacts_reused,
            artifacts_marked_stale=artifacts_marked_stale,
            affected_step_ids=affected_step_ids,
            obsolete_step_ids=obsolete_step_ids,
            task_ids=new_task_ids,
            artifact_ids={
                step_id: tuple(sorted(ids)) for step_id, ids in sorted(new_artifact_ids.items())
            },
        )

        self._record_reconciliation(result)
        return result

    def _record_reconciliation(
        self,
        result: ReconciliationResult,
    ) -> None:
        """Persist the result of a plan reconciliation."""

        with self._connection() as connection:
            connection.execute(
                """
                INSERT INTO construction_reconciliations (
                    old_plan_id,
                    new_plan_id,
                    reconciled_at,
                    summary_json
                )
                VALUES (?, ?, ?, ?)
                ON CONFLICT(old_plan_id, new_plan_id)
                DO UPDATE SET
                    reconciled_at = excluded.reconciled_at,
                    summary_json = excluded.summary_json
                """,
                (
                    result.old_plan_id,
                    result.new_plan_id,
                    _timestamp(),
                    _json_dump(result.to_dict()),
                ),
            )

    def get_plan_reconciliations(
        self,
        plan_id: str,
    ) -> list[dict[str, Any]]:
        """Return reconciliation history involving a plan."""

        self.get_plan_metadata(plan_id)

        with self._connection() as connection:
            rows = connection.execute(
                """
                SELECT
                    old_plan_id,
                    new_plan_id,
                    reconciled_at,
                    summary_json
                FROM construction_reconciliations
                WHERE old_plan_id = ? OR new_plan_id = ?
                ORDER BY reconciled_at
                """,
                (plan_id, plan_id),
            ).fetchall()

        return [
            {
                "old_plan_id": row["old_plan_id"],
                "new_plan_id": row["new_plan_id"],
                "reconciled_at": row["reconciled_at"],
                "summary": json.loads(row["summary_json"]),
            }
            for row in rows
        ]
