"""SQLite-backed project asset catalog."""

from __future__ import annotations

import json
import sqlite3
import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from worldengine.assets.models import AssetRecord

SQLITE_BUSY_TIMEOUT_SECONDS = 30


def _timestamp() -> str:
    return datetime.now(UTC).isoformat()


class AssetCatalog:
    """Store searchable asset metadata in the engine's operational database."""

    def __init__(self, database_path: str | Path) -> None:
        self.database_path = Path(database_path)
        self.database_path.parent.mkdir(parents=True, exist_ok=True)
        self._initialize()

    @contextmanager
    def _connection(
        self,
        *,
        write: bool = False,
    ) -> Iterator[sqlite3.Connection]:
        """Provide a transaction-scoped connection with bounded lock waiting."""

        connection = sqlite3.connect(
            self.database_path,
            timeout=SQLITE_BUSY_TIMEOUT_SECONDS,
        )
        connection.row_factory = sqlite3.Row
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

    def _initialize(self) -> None:
        with self._connection(write=True) as connection:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS project_assets (
                    asset_id TEXT PRIMARY KEY,
                    project_id TEXT NOT NULL,
                    name TEXT NOT NULL,
                    description TEXT NOT NULL,
                    category TEXT NOT NULL,
                    storage_mode TEXT NOT NULL,
                    relative_path TEXT NOT NULL,
                    media_type TEXT,
                    size_bytes INTEGER NOT NULL,
                    sha256 TEXT NOT NULL,
                    tags_json TEXT NOT NULL,
                    metadata_json TEXT NOT NULL,
                    artifact_id TEXT,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
                """
            )
            connection.execute(
                """
                CREATE INDEX IF NOT EXISTS idx_project_assets_project
                ON project_assets(project_id)
                """
            )
            connection.execute(
                """
                CREATE INDEX IF NOT EXISTS idx_project_assets_hash
                ON project_assets(project_id, sha256)
                """
            )
            connection.execute(
                """
                CREATE INDEX IF NOT EXISTS idx_project_assets_category
                ON project_assets(project_id, category)
                """
            )

    def add(
        self,
        *,
        project_id: str,
        name: str,
        description: str,
        category: str,
        storage_mode: str,
        relative_path: str,
        media_type: str | None,
        size_bytes: int,
        sha256: str,
        tags: list[str] | None = None,
        metadata: dict[str, Any] | None = None,
        artifact_id: str | None = None,
    ) -> AssetRecord:
        """Add an asset record without overwriting an existing record."""

        if not project_id.strip() or not name.strip():
            raise ValueError("Project ID and asset name are required.")

        if storage_mode not in {"project", "external"}:
            raise ValueError("Invalid asset storage mode.")

        if size_bytes < 0:
            raise ValueError("Asset size cannot be negative.")

        if len(sha256) != 64 or any(char not in "0123456789abcdef" for char in sha256.lower()):
            raise ValueError("Asset SHA-256 must contain 64 hexadecimal characters.")

        asset_id = str(uuid.uuid4())
        now = _timestamp()
        normalized_tags = sorted({tag.strip() for tag in (tags or []) if tag.strip()})
        normalized_metadata = metadata or {}

        tags_json = json.dumps(normalized_tags, ensure_ascii=False)
        metadata_json = json.dumps(
            normalized_metadata,
            sort_keys=True,
            ensure_ascii=False,
            allow_nan=False,
        )

        with self._connection(write=True) as connection:
            connection.execute(
                """
                INSERT INTO project_assets (
                    asset_id, project_id, name, description, category,
                    storage_mode, relative_path, media_type, size_bytes,
                    sha256, tags_json, metadata_json, artifact_id,
                    created_at, updated_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    asset_id,
                    project_id,
                    name.strip(),
                    description,
                    category,
                    storage_mode,
                    relative_path,
                    media_type,
                    size_bytes,
                    sha256.lower(),
                    tags_json,
                    metadata_json,
                    artifact_id,
                    now,
                    now,
                ),
            )

        return self.get(asset_id)

    def get(self, asset_id: str, *, available: bool = True) -> AssetRecord:
        """Retrieve an asset record."""

        with self._connection() as connection:
            row = connection.execute(
                "SELECT * FROM project_assets WHERE asset_id = ?",
                (asset_id,),
            ).fetchone()

        if row is None:
            raise KeyError(f"Unknown asset: {asset_id}")

        return self._from_row(row, available=available)

    def list(
        self,
        *,
        project_id: str,
        category: str | None = None,
        tag: str | None = None,
        query: str | None = None,
        available: bool = True,
    ) -> list[AssetRecord]:
        """Search assets within one project."""

        clauses = ["project_id = ?"]
        parameters: list[str] = [project_id]

        if category is not None:
            clauses.append("category = ?")
            parameters.append(category)

        if tag is not None:
            clauses.append("tags_json LIKE ?")
            parameters.append(f'%"{tag}"%')

        if query:
            clauses.append("(name LIKE ? OR description LIKE ?)")
            pattern = f"%{query}%"
            parameters.extend((pattern, pattern))

        with self._connection() as connection:
            rows = connection.execute(
                "SELECT * FROM project_assets WHERE "
                + " AND ".join(clauses)
                + " ORDER BY name, asset_id",
                tuple(parameters),
            ).fetchall()

        return [self._from_row(row, available=available) for row in rows]

    def update_metadata(
        self,
        asset_id: str,
        *,
        name: str | None = None,
        description: str | None = None,
        category: str | None = None,
        tags: list[str] | None = None,
        metadata: dict[str, Any] | None = None,
        artifact_id: str | None = None,
    ) -> AssetRecord:
        """Update descriptive metadata without changing file identity.

        The current row is read only after the write reservation is acquired.
        Concurrent partial updates therefore do not overwrite one another
        using stale metadata.
        """

        with self._connection(write=True) as connection:
            row = connection.execute(
                "SELECT * FROM project_assets WHERE asset_id = ?",
                (asset_id,),
            ).fetchone()

            if row is None:
                raise KeyError(f"Unknown asset: {asset_id}")

            current = self._from_row(row, available=True)

            values = {
                "name": current.name if name is None else name.strip(),
                "description": (current.description if description is None else description),
                "category": current.category if category is None else category,
                "tags_json": json.dumps(
                    current.tags
                    if tags is None
                    else sorted({tag.strip() for tag in tags if tag.strip()}),
                    ensure_ascii=False,
                ),
                "metadata_json": json.dumps(
                    current.metadata if metadata is None else metadata,
                    sort_keys=True,
                    ensure_ascii=False,
                    allow_nan=False,
                ),
                "artifact_id": (current.artifact_id if artifact_id is None else artifact_id),
            }

            if not values["name"]:
                raise ValueError("Asset name cannot be empty.")

            connection.execute(
                """
                UPDATE project_assets
                SET name = ?, description = ?, category = ?,
                    tags_json = ?, metadata_json = ?, artifact_id = ?,
                    updated_at = ?
                WHERE asset_id = ?
                """,
                (
                    values["name"],
                    values["description"],
                    values["category"],
                    values["tags_json"],
                    values["metadata_json"],
                    values["artifact_id"],
                    _timestamp(),
                    asset_id,
                ),
            )

        return self.get(asset_id)

    def remove_record(self, asset_id: str) -> None:
        """Remove catalog metadata without deleting the underlying file."""

        with self._connection(write=True) as connection:
            cursor = connection.execute(
                "DELETE FROM project_assets WHERE asset_id = ?",
                (asset_id,),
            )

            if cursor.rowcount == 0:
                raise KeyError(f"Unknown asset: {asset_id}")

    @staticmethod
    def _from_row(row: sqlite3.Row, *, available: bool) -> AssetRecord:
        return AssetRecord(
            id=row["asset_id"],
            project_id=row["project_id"],
            name=row["name"],
            description=row["description"],
            category=row["category"],
            storage_mode=row["storage_mode"],
            relative_path=row["relative_path"],
            media_type=row["media_type"],
            size_bytes=row["size_bytes"],
            sha256=row["sha256"],
            tags=json.loads(row["tags_json"]),
            metadata=json.loads(row["metadata_json"]),
            artifact_id=row["artifact_id"],
            created_at=row["created_at"],
            updated_at=row["updated_at"],
            available=available,
        )

    def export_project_records(self, project_id: str) -> list[dict[str, Any]]:
        """Return portable asset records for one project."""

        records = self.list(
            project_id=project_id,
            available=False,
        )

        return [
            {
                "id": record.id,
                "project_id": record.project_id,
                "name": record.name,
                "description": record.description,
                "category": record.category,
                "storage_mode": record.storage_mode,
                "relative_path": record.relative_path,
                "media_type": record.media_type,
                "size_bytes": record.size_bytes,
                "sha256": record.sha256,
                "tags": record.tags,
                "metadata": record.metadata,
                "artifact_id": record.artifact_id,
                "created_at": record.created_at,
                "updated_at": record.updated_at,
            }
            for record in records
        ]

    @staticmethod
    def _assert_asset_ids_available(
        connection: sqlite3.Connection,
        asset_ids: list[str],
    ) -> None:
        """Check duplicate and existing IDs using the supplied connection."""

        seen: set[str] = set()

        for asset_id in asset_ids:
            if asset_id in seen:
                raise ValueError(f"Duplicate asset ID in import: {asset_id}")
            seen.add(asset_id)

            row = connection.execute(
                "SELECT 1 FROM project_assets WHERE asset_id = ?",
                (asset_id,),
            ).fetchone()

            if row is not None:
                raise ValueError(f"Asset ID already exists in the catalog: {asset_id}")

    def assert_asset_ids_available(self, asset_ids: list[str]) -> None:
        """Raise when any requested asset ID already exists."""

        seen: set[str] = set()

        for asset_id in asset_ids:
            if asset_id in seen:
                raise ValueError(f"Duplicate asset ID in import: {asset_id}")
            seen.add(asset_id)

        with self._connection() as connection:
            self._assert_asset_ids_available(connection, asset_ids)

    def import_project_records(
        self,
        project_id: str,
        records: list[dict[str, Any]],
    ) -> None:
        """Import portable asset records in one serialized transaction.

        Existing asset IDs are never overwritten. Identity checks and
        inserts occur under the same write reservation, so two concurrent
        imports cannot both pass a stale preflight check.
        """

        asset_ids: list[str] = []

        for record in records:
            if record.get("project_id") != project_id:
                raise ValueError("Asset record belongs to a different project.")
            asset_ids.append(record["id"])

        try:
            with self._connection(write=True) as connection:
                self._assert_asset_ids_available(connection, asset_ids)

                for record in records:
                    connection.execute(
                        """
                        INSERT INTO project_assets (
                            asset_id,
                            project_id,
                            name,
                            description,
                            category,
                            storage_mode,
                            relative_path,
                            media_type,
                            size_bytes,
                            sha256,
                            tags_json,
                            metadata_json,
                            artifact_id,
                            created_at,
                            updated_at
                        )
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            record["id"],
                            project_id,
                            record["name"],
                            record["description"],
                            record["category"],
                            record["storage_mode"],
                            record["relative_path"],
                            record["media_type"],
                            record["size_bytes"],
                            record["sha256"],
                            json.dumps(
                                record["tags"],
                                ensure_ascii=False,
                            ),
                            json.dumps(
                                record["metadata"],
                                ensure_ascii=False,
                                sort_keys=True,
                                allow_nan=False,
                            ),
                            record.get("artifact_id"),
                            record["created_at"],
                            record["updated_at"],
                        ),
                    )
        except sqlite3.IntegrityError as exc:
            raise ValueError("An asset ID or catalog constraint prevented the import.") from exc
