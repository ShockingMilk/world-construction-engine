"""SQLite-backed construction task and checkpoint tracking."""

from __future__ import annotations

import json
import sqlite3
import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

SQLITE_BUSY_TIMEOUT_SECONDS = 30

TASK_STATUSES = {
    "queued",
    "running",
    "blocked",
    "completed",
    "failed",
}

ALLOWED_TRANSITIONS = {
    "queued": {"running", "blocked", "failed"},
    "running": {"completed", "failed", "queued"},
    "blocked": {"queued", "failed"},
    "completed": {"queued"},
    "failed": {"queued"},
}


def _timestamp() -> str:
    return datetime.now(UTC).isoformat()


@dataclass(frozen=True)
class ConstructionTask:
    """A persisted construction task."""

    id: str
    name: str
    description: str
    status: str
    payload: dict[str, Any]
    created_at: str
    updated_at: str


@dataclass(frozen=True)
class ConstructionCheckpoint:
    """A persisted task checkpoint."""

    id: int
    task_id: str
    name: str
    payload: dict[str, Any]
    created_at: str


class TaskStore:
    """Manage construction tasks and checkpoints in SQLite."""

    def __init__(self, database_path: str | Path) -> None:
        self.database_path = Path(database_path)
        self.database_path.parent.mkdir(parents=True, exist_ok=True)
        self._initialize_database()

    @contextmanager
    def _connection(
        self,
        *,
        write: bool = False,
    ) -> Iterator[sqlite3.Connection]:
        """Provide a transaction-scoped SQLite connection.

        Write transactions acquire their reservation before reading state.
        This prevents competing writers from making decisions using the
        same stale state.

        Read operations retain SQLite's normal deferred transaction behavior.
        """

        connection = sqlite3.connect(
            self.database_path,
            timeout=SQLITE_BUSY_TIMEOUT_SECONDS,
        )
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        connection.execute(f"PRAGMA busy_timeout = {SQLITE_BUSY_TIMEOUT_SECONDS * 1000}")

        try:
            if write:
                connection.execute("BEGIN IMMEDIATE")

            yield connection
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    def _initialize_database(self) -> None:
        with self._connection(write=True) as connection:
            connection.executescript(
                """
                CREATE TABLE IF NOT EXISTS tasks (
                    id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    description TEXT NOT NULL DEFAULT '',
                    status TEXT NOT NULL,
                    payload TEXT NOT NULL DEFAULT '{}',
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS task_dependencies (
                    task_id TEXT NOT NULL,
                    dependency_id TEXT NOT NULL,
                    PRIMARY KEY (task_id, dependency_id),
                    FOREIGN KEY (task_id) REFERENCES tasks(id)
                        ON DELETE CASCADE,
                    FOREIGN KEY (dependency_id) REFERENCES tasks(id)
                        ON DELETE CASCADE
                );

                CREATE TABLE IF NOT EXISTS checkpoints (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    task_id TEXT NOT NULL,
                    name TEXT NOT NULL,
                    payload TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    FOREIGN KEY (task_id) REFERENCES tasks(id)
                        ON DELETE CASCADE
                );

                CREATE INDEX IF NOT EXISTS idx_tasks_status
                    ON tasks(status);

                CREATE INDEX IF NOT EXISTS idx_checkpoints_task
                    ON checkpoints(task_id, id);
                """
            )

    @staticmethod
    def _task_from_row(row: sqlite3.Row) -> ConstructionTask:
        return ConstructionTask(
            id=row["id"],
            name=row["name"],
            description=row["description"],
            status=row["status"],
            payload=json.loads(row["payload"]),
            created_at=row["created_at"],
            updated_at=row["updated_at"],
        )

    def create_task(
        self,
        name: str,
        description: str = "",
        payload: dict[str, Any] | None = None,
        dependencies: list[str] | None = None,
    ) -> ConstructionTask:
        """Create a task and its dependency relationships."""

        if not name.strip():
            raise ValueError("Task name cannot be empty.")

        task_id = str(uuid.uuid4())
        now = _timestamp()
        task_payload = payload or {}
        dependency_ids = dependencies or []

        if task_id in dependency_ids:
            raise ValueError("A task cannot depend on itself.")

        if len(dependency_ids) != len(set(dependency_ids)):
            raise ValueError("Task dependencies must be unique.")

        with self._connection(write=True) as connection:
            for dependency_id in dependency_ids:
                dependency = connection.execute(
                    "SELECT id FROM tasks WHERE id = ?",
                    (dependency_id,),
                ).fetchone()

                if dependency is None:
                    raise ValueError(f"Unknown task dependency: {dependency_id}")

            connection.execute(
                """
                INSERT INTO tasks (
                    id, name, description, status,
                    payload, created_at, updated_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    task_id,
                    name.strip(),
                    description,
                    "queued",
                    json.dumps(task_payload),
                    now,
                    now,
                ),
            )

            for dependency_id in dependency_ids:
                connection.execute(
                    """
                    INSERT INTO task_dependencies (task_id, dependency_id)
                    VALUES (?, ?)
                    """,
                    (task_id, dependency_id),
                )

        return self.get_task(task_id)

    def get_task(self, task_id: str) -> ConstructionTask:
        """Retrieve a task by ID."""

        with self._connection() as connection:
            row = connection.execute(
                "SELECT * FROM tasks WHERE id = ?",
                (task_id,),
            ).fetchone()

        if row is None:
            raise KeyError(f"Unknown task: {task_id}")

        return self._task_from_row(row)

    def list_tasks(
        self,
        status: str | None = None,
    ) -> list[ConstructionTask]:
        """List tasks, optionally filtering by status."""

        if status is not None and status not in TASK_STATUSES:
            raise ValueError(f"Invalid task status: {status}")

        query = "SELECT * FROM tasks"
        parameters: tuple[str, ...] = ()

        if status is not None:
            query += " WHERE status = ?"
            parameters = (status,)

        query += " ORDER BY created_at, id"

        with self._connection() as connection:
            rows = connection.execute(query, parameters).fetchall()

        return [self._task_from_row(row) for row in rows]

    def dependencies(self, task_id: str) -> list[str]:
        """Return the dependency IDs of a task."""

        with self._connection() as connection:
            rows = connection.execute(
                """
                SELECT dependency_id
                FROM task_dependencies
                WHERE task_id = ?
                ORDER BY dependency_id
                """,
                (task_id,),
            ).fetchall()

        return [row["dependency_id"] for row in rows]

    def set_status(
        self,
        task_id: str,
        new_status: str,
    ) -> ConstructionTask:
        """Update a task status while enforcing valid transitions."""

        if new_status not in TASK_STATUSES:
            raise ValueError(f"Invalid task status: {new_status}")

        with self._connection(write=True) as connection:
            row = connection.execute(
                "SELECT status FROM tasks WHERE id = ?",
                (task_id,),
            ).fetchone()

            if row is None:
                raise KeyError(f"Unknown task: {task_id}")

            current_status = row["status"]

            if new_status not in ALLOWED_TRANSITIONS[current_status]:
                raise ValueError(f"Invalid task transition: {current_status} -> {new_status}")

            if new_status == "running":
                incomplete = connection.execute(
                    """
                    SELECT COUNT(*) AS count
                    FROM task_dependencies AS dependencies
                    JOIN tasks
                        ON tasks.id = dependencies.dependency_id
                    WHERE dependencies.task_id = ?
                      AND tasks.status != 'completed'
                    """,
                    (task_id,),
                ).fetchone()["count"]

                if incomplete:
                    raise ValueError("Task dependencies must be completed before execution.")

            connection.execute(
                """
                UPDATE tasks
                SET status = ?, updated_at = ?
                WHERE id = ?
                """,
                (new_status, _timestamp(), task_id),
            )

        return self.get_task(task_id)

    def save_checkpoint(
        self,
        task_id: str,
        name: str,
        payload: dict[str, Any],
    ) -> ConstructionCheckpoint:
        """Save a named checkpoint for a task."""

        if not name.strip():
            raise ValueError("Checkpoint name cannot be empty.")

        created_at = _timestamp()

        with self._connection(write=True) as connection:
            task = connection.execute(
                "SELECT id FROM tasks WHERE id = ?",
                (task_id,),
            ).fetchone()

            if task is None:
                raise KeyError(f"Unknown task: {task_id}")

            cursor = connection.execute(
                """
                INSERT INTO checkpoints (
                    task_id, name, payload, created_at
                )
                VALUES (?, ?, ?, ?)
                """,
                (
                    task_id,
                    name.strip(),
                    json.dumps(payload),
                    created_at,
                ),
            )

            checkpoint_id = cursor.lastrowid

        return ConstructionCheckpoint(
            id=checkpoint_id,
            task_id=task_id,
            name=name.strip(),
            payload=payload,
            created_at=created_at,
        )

    def latest_checkpoint(
        self,
        task_id: str,
    ) -> ConstructionCheckpoint | None:
        """Retrieve the latest checkpoint for a task."""

        with self._connection() as connection:
            row = connection.execute(
                """
                SELECT *
                FROM checkpoints
                WHERE task_id = ?
                ORDER BY id DESC
                LIMIT 1
                """,
                (task_id,),
            ).fetchone()

        if row is None:
            return None

        return ConstructionCheckpoint(
            id=row["id"],
            task_id=row["task_id"],
            name=row["name"],
            payload=json.loads(row["payload"]),
            created_at=row["created_at"],
        )
