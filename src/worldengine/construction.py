"""Convert deterministic construction plans into persistent tasks."""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from worldengine.planning import ConstructionPlan, PlanStep
from worldengine.tasks import ConstructionTask, TaskStore


def _timestamp() -> str:
    return datetime.now(UTC).isoformat()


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
        """Return the total number of tasks associated with the plan."""

        return len(self.task_ids)


class ConstructionManager:
    """Manage the conversion of construction plans into persistent tasks.

    The TaskStore remains authoritative for task status, dependencies,
    checkpoints, and execution prerequisites.

    This manager adds the association between a construction plan and
    its persistent task records.
    """

    def __init__(self, task_store: TaskStore) -> None:
        self.task_store = task_store
        self.database_path = Path(task_store.database_path)
        self._initialize_database()

    def _connection(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.database_path)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        return connection

    def _initialize_database(self) -> None:
        """Create construction-plan association tables."""

        with self._connection() as connection:
            connection.executescript(
                """
                CREATE TABLE IF NOT EXISTS construction_plans (
                    plan_id TEXT PRIMARY KEY,
                    blueprint_id TEXT NOT NULL,
                    blueprint_fingerprint TEXT NOT NULL,
                    schema_version TEXT NOT NULL,
                    imported_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS construction_plan_tasks (
                    plan_id TEXT NOT NULL,
                    step_id TEXT NOT NULL,
                    task_id TEXT NOT NULL UNIQUE,
                    PRIMARY KEY (plan_id, step_id),
                    FOREIGN KEY (plan_id)
                        REFERENCES construction_plans(plan_id)
                        ON DELETE CASCADE,
                    FOREIGN KEY (task_id)
                        REFERENCES tasks(id)
                        ON DELETE CASCADE
                );

                CREATE INDEX IF NOT EXISTS idx_construction_plan_tasks
                    ON construction_plan_tasks(plan_id);
                """
            )

    @staticmethod
    def _ordered_steps(plan: ConstructionPlan) -> list[PlanStep]:
        """Return plan steps in dependency-safe order.

        This deliberately validates the dependency graph again at the
        orchestration boundary rather than trusting arbitrary plan input.
        """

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

    def _existing_plan(
        self,
        plan: ConstructionPlan,
    ) -> bool:
        """Validate an existing plan record and report whether it exists."""

        with self._connection() as connection:
            row = connection.execute(
                """
                SELECT blueprint_id, blueprint_fingerprint, schema_version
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
        )
        actual = (
            row["blueprint_id"],
            row["blueprint_fingerprint"],
            row["schema_version"],
        )

        if actual != expected:
            raise ValueError(
                "The existing plan ID is associated with different "
                "blueprint data. Refusing to reuse its tasks."
            )

        return True

    def _record_plan(self, plan: ConstructionPlan) -> None:
        """Persist the plan identity before importing its steps."""

        with self._connection() as connection:
            connection.execute(
                """
                INSERT OR IGNORE INTO construction_plans (
                    plan_id,
                    blueprint_id,
                    blueprint_fingerprint,
                    schema_version,
                    imported_at
                )
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    plan.id,
                    plan.blueprint_id,
                    plan.blueprint_fingerprint,
                    plan.schema_version,
                    _timestamp(),
                ),
            )

    def _mapped_task_id(
        self,
        plan_id: str,
        step_id: str,
    ) -> str | None:
        """Return the task ID already associated with a plan step."""

        with self._connection() as connection:
            row = connection.execute(
                """
                SELECT task_id
                FROM construction_plan_tasks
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
        """Persist the association between a plan step and its task."""

        with self._connection() as connection:
            connection.execute(
                """
                INSERT INTO construction_plan_tasks (
                    plan_id,
                    step_id,
                    task_id
                )
                VALUES (?, ?, ?)
                ON CONFLICT(plan_id, step_id)
                DO UPDATE SET task_id = excluded.task_id
                """,
                (plan_id, step_id, task_id),
            )

    def _find_recoverable_task(
        self,
        plan_id: str,
        step_id: str,
    ) -> ConstructionTask | None:
        """Find a task created before an interrupted mapping write."""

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
            }
        }

    def import_plan(
        self,
        plan: ConstructionPlan,
    ) -> PlanImportResult:
        """Import a plan into the persistent task store.

        Re-importing the same plan reuses its existing tasks. Tasks are
        created in dependency-safe order, so every referenced dependency
        exists before its dependent task is created.
        """

        ordered_steps = self._ordered_steps(plan)
        self._existing_plan(plan)
        self._record_plan(plan)

        task_ids: dict[str, str] = {}
        tasks_created = 0
        tasks_reused = 0

        for step in ordered_steps:
            mapped_task_id = self._mapped_task_id(plan.id, step.id)

            if mapped_task_id is not None:
                try:
                    task = self.task_store.get_task(mapped_task_id)
                except KeyError:
                    # The task was removed independently. Recreate it below.
                    task = None

                if task is not None:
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
                dependency_task_ids = [
                    task_ids[dependency_id] for dependency_id in step.dependencies
                ]

                task = self.task_store.create_task(
                    name=step.title,
                    description=step.description,
                    payload=self._task_payload(plan, step),
                    dependencies=dependency_task_ids,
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

        with self._connection() as connection:
            plan = connection.execute(
                """
                SELECT plan_id
                FROM construction_plans
                WHERE plan_id = ?
                """,
                (plan_id,),
            ).fetchone()

            if plan is None:
                raise KeyError(f"Unknown construction plan: {plan_id}")

            rows = connection.execute(
                """
                SELECT step_id, task_id
                FROM construction_plan_tasks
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
