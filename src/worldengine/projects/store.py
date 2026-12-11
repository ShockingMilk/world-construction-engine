"""SQLite-backed project registration catalog."""

from __future__ import annotations

import sqlite3
from contextlib import closing
from pathlib import Path

from worldengine.projects.models import ProjectManifest, ProjectMetadata


class ProjectStore:
    """Index projects without making the engine database their source of truth.

    The manifest remains authoritative for project identity and settings.
    This store is an engine-local index that remembers projects the user
    has opened or created.
    """

    def __init__(self, database_path: str | Path) -> None:
        self.database_path = Path(database_path)
        self.database_path.parent.mkdir(parents=True, exist_ok=True)
        self._initialize()

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.database_path)
        connection.row_factory = sqlite3.Row
        return connection

    def _initialize(self) -> None:
        with closing(self._connect()) as connection:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS projects (
                    project_id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    description TEXT NOT NULL,
                    project_path TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    registered_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                )
                """
            )
            connection.execute(
                """
                CREATE INDEX IF NOT EXISTS idx_projects_name
                ON projects(name)
                """
            )
            connection.commit()

    def register(
        self,
        manifest: ProjectManifest,
        project_path: str | Path,
    ) -> ProjectMetadata:
        """Register or refresh a project location."""

        root = Path(project_path).expanduser().resolve()

        with closing(self._connect()) as connection:
            connection.execute(
                """
                INSERT INTO projects (
                    project_id,
                    name,
                    description,
                    project_path,
                    created_at,
                    updated_at
                )
                VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT(project_id) DO UPDATE SET
                    name = excluded.name,
                    description = excluded.description,
                    project_path = excluded.project_path,
                    updated_at = excluded.updated_at
                """,
                (
                    manifest.project.id,
                    manifest.project.name,
                    manifest.project.description,
                    str(root),
                    manifest.project.created_at,
                    manifest.project.updated_at,
                ),
            )
            connection.commit()

        return self.get(manifest.project.id)

    def get(self, project_id: str) -> ProjectMetadata:
        """Retrieve one registered project."""

        with closing(self._connect()) as connection:
            row = connection.execute(
                "SELECT * FROM projects WHERE project_id = ?",
                (project_id,),
            ).fetchone()

        if row is None:
            raise KeyError(f"Unknown project: {project_id}")

        return self._from_row(row)

    def list(self) -> list[ProjectMetadata]:
        """List registered projects, including unavailable locations."""

        with closing(self._connect()) as connection:
            rows = connection.execute("SELECT * FROM projects ORDER BY name, project_id").fetchall()

        return [self._from_row(row) for row in rows]

    def remove(self, project_id: str) -> None:
        """Remove a project from the local index without deleting its files."""

        with closing(self._connect()) as connection:
            cursor = connection.execute(
                "DELETE FROM projects WHERE project_id = ?",
                (project_id,),
            )
            connection.commit()

        if cursor.rowcount == 0:
            raise KeyError(f"Unknown project: {project_id}")

    @staticmethod
    def _from_row(row: sqlite3.Row) -> ProjectMetadata:
        project_path = Path(row["project_path"])

        return ProjectMetadata(
            project_id=row["project_id"],
            name=row["name"],
            description=row["description"],
            project_path=row["project_path"],
            created_at=row["created_at"],
            updated_at=row["updated_at"],
            available=project_path.is_dir(),
        )
