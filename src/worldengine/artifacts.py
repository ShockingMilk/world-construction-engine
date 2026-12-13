"""SQLite-backed artifact records, provenance, and validation history."""

from __future__ import annotations

import json
import re
import sqlite3
import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path, PurePosixPath, PureWindowsPath
from typing import Any

from worldengine.validation import (
    ValidationContract,
    ValidationIssue,
    ValidationResult,
    validate_payload,
)

SQLITE_BUSY_TIMEOUT_SECONDS = 30

ARTIFACT_STATUSES = {
    "registered",
    "validated",
    "approved",
    "rejected",
    "stale",
}

ARTIFACT_TRANSITIONS = {
    "registered": {"validated", "rejected", "stale"},
    "validated": {"approved", "rejected", "stale"},
    "approved": {"rejected", "stale"},
    "rejected": {"registered", "stale"},
    "stale": {"registered"},
}

SHA256_PATTERN = re.compile(r"^[a-fA-F0-9]{64}$")


def _timestamp() -> str:
    return datetime.now(UTC).isoformat()


def _json_dump(value: Any) -> str:
    return json.dumps(
        value,
        sort_keys=True,
        ensure_ascii=False,
        allow_nan=False,
    )


def _validate_relative_path(value: str) -> str:
    """Validate a portable relative artifact file path."""

    if not value or not value.strip():
        raise ValueError("Artifact path cannot be empty.")

    normalized = value.replace("\\", "/")
    posix_path = PurePosixPath(normalized)
    windows_path = PureWindowsPath(value)

    if posix_path.is_absolute() or windows_path.is_absolute() or windows_path.drive:
        raise ValueError("Artifact paths must be relative.")

    if not posix_path.parts:
        raise ValueError("Artifact path must identify a file.")

    if ".." in posix_path.parts or ".." in windows_path.parts:
        raise ValueError("Artifact paths cannot traverse parent directories.")

    return str(posix_path)


def _validate_fingerprint(value: str, label: str) -> str:
    if not SHA256_PATTERN.fullmatch(value):
        raise ValueError(f"{label} must be a 64-character SHA-256 value.")

    return value.lower()


@dataclass(frozen=True)
class ArtifactRecord:
    """Persisted metadata for a generated or imported artifact."""

    id: str
    plan_id: str
    step_id: str
    artifact_type: str
    relative_path: str
    sha256: str | None
    media_type: str | None
    status: str
    source_fingerprint: str
    provenance: dict[str, Any]
    metadata: dict[str, Any]
    created_at: str
    updated_at: str


@dataclass(frozen=True)
class ArtifactValidationRecord:
    """A persisted validation attempt for an artifact."""

    id: int
    artifact_id: str
    contract_id: str
    passed: bool
    issues: tuple[ValidationIssue, ...]
    checked_at: str


class ArtifactStore:
    """Persist artifact metadata and validation history in SQLite.

    The store intentionally records artifact paths and metadata; it does
    not generate files or assume a particular asset storage location.
    """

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

        Write transactions reserve the database for writing before reading
        state. This prevents concurrent writers from making lifecycle
        decisions from the same stale state.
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
                CREATE TABLE IF NOT EXISTS artifacts (
                    id TEXT PRIMARY KEY,
                    plan_id TEXT NOT NULL,
                    step_id TEXT NOT NULL,
                    artifact_type TEXT NOT NULL,
                    relative_path TEXT NOT NULL,
                    sha256 TEXT,
                    media_type TEXT,
                    status TEXT NOT NULL,
                    source_fingerprint TEXT NOT NULL,
                    provenance TEXT NOT NULL,
                    metadata TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE INDEX IF NOT EXISTS idx_artifacts_plan
                    ON artifacts(plan_id);

                CREATE INDEX IF NOT EXISTS idx_artifacts_step
                    ON artifacts(step_id);

                CREATE INDEX IF NOT EXISTS idx_artifacts_status
                    ON artifacts(status);

                CREATE TABLE IF NOT EXISTS artifact_validations (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    artifact_id TEXT NOT NULL,
                    contract_id TEXT NOT NULL,
                    passed INTEGER NOT NULL,
                    issues TEXT NOT NULL,
                    checked_at TEXT NOT NULL,
                    FOREIGN KEY (artifact_id) REFERENCES artifacts(id)
                        ON DELETE CASCADE
                );

                CREATE INDEX IF NOT EXISTS idx_artifact_validations_artifact
                    ON artifact_validations(artifact_id, id);
                """
            )

    @staticmethod
    def _artifact_from_row(row: sqlite3.Row) -> ArtifactRecord:
        return ArtifactRecord(
            id=row["id"],
            plan_id=row["plan_id"],
            step_id=row["step_id"],
            artifact_type=row["artifact_type"],
            relative_path=row["relative_path"],
            sha256=row["sha256"],
            media_type=row["media_type"],
            status=row["status"],
            source_fingerprint=row["source_fingerprint"],
            provenance=json.loads(row["provenance"]),
            metadata=json.loads(row["metadata"]),
            created_at=row["created_at"],
            updated_at=row["updated_at"],
        )

    def register_artifact(
        self,
        *,
        plan_id: str,
        step_id: str,
        artifact_type: str,
        relative_path: str,
        source_fingerprint: str,
        provenance: dict[str, Any],
        sha256_digest: str | None = None,
        media_type: str | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> ArtifactRecord:
        """Register an artifact and its generation provenance."""

        for label, value in (
            ("Plan ID", plan_id),
            ("Step ID", step_id),
            ("Artifact type", artifact_type),
        ):
            if not value.strip():
                raise ValueError(f"{label} cannot be empty.")

        safe_path = _validate_relative_path(relative_path)
        fingerprint = _validate_fingerprint(
            source_fingerprint,
            "Source fingerprint",
        )

        if sha256_digest is not None:
            sha256_digest = _validate_fingerprint(
                sha256_digest,
                "Artifact SHA-256",
            )

        if not isinstance(provenance, dict):
            raise TypeError("Artifact provenance must be a dictionary.")

        artifact_metadata = metadata or {}

        if not isinstance(artifact_metadata, dict):
            raise TypeError("Artifact metadata must be a dictionary.")

        provenance_json = _json_dump(provenance)
        metadata_json = _json_dump(artifact_metadata)

        artifact_id = str(uuid.uuid4())
        now = _timestamp()

        with self._connection(write=True) as connection:
            connection.execute(
                """
                INSERT INTO artifacts (
                    id,
                    plan_id,
                    step_id,
                    artifact_type,
                    relative_path,
                    sha256,
                    media_type,
                    status,
                    source_fingerprint,
                    provenance,
                    metadata,
                    created_at,
                    updated_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    artifact_id,
                    plan_id,
                    step_id,
                    artifact_type,
                    safe_path,
                    sha256_digest,
                    media_type,
                    "registered",
                    fingerprint,
                    provenance_json,
                    metadata_json,
                    now,
                    now,
                ),
            )

        return self.get_artifact(artifact_id)

    def get_artifact(self, artifact_id: str) -> ArtifactRecord:
        """Retrieve one artifact by identifier."""

        with self._connection() as connection:
            row = connection.execute(
                "SELECT * FROM artifacts WHERE id = ?",
                (artifact_id,),
            ).fetchone()

        if row is None:
            raise KeyError(f"Unknown artifact: {artifact_id}")

        return self._artifact_from_row(row)

    def list_artifacts(
        self,
        *,
        status: str | None = None,
        plan_id: str | None = None,
        step_id: str | None = None,
    ) -> list[ArtifactRecord]:
        """List artifacts with optional status, plan, and step filters."""

        if status is not None and status not in ARTIFACT_STATUSES:
            raise ValueError(f"Invalid artifact status: {status}")

        clauses: list[str] = []
        parameters: list[str] = []

        if status is not None:
            clauses.append("status = ?")
            parameters.append(status)

        if plan_id is not None:
            clauses.append("plan_id = ?")
            parameters.append(plan_id)

        if step_id is not None:
            clauses.append("step_id = ?")
            parameters.append(step_id)

        query = "SELECT * FROM artifacts"

        if clauses:
            query += " WHERE " + " AND ".join(clauses)

        query += " ORDER BY created_at, id"

        with self._connection() as connection:
            rows = connection.execute(
                query,
                tuple(parameters),
            ).fetchall()

        return [self._artifact_from_row(row) for row in rows]

    def set_status(
        self,
        artifact_id: str,
        new_status: str,
    ) -> ArtifactRecord:
        """Change artifact status while enforcing lifecycle transitions."""

        if new_status not in ARTIFACT_STATUSES:
            raise ValueError(f"Invalid artifact status: {new_status}")

        with self._connection(write=True) as connection:
            row = connection.execute(
                "SELECT status FROM artifacts WHERE id = ?",
                (artifact_id,),
            ).fetchone()

            if row is None:
                raise KeyError(f"Unknown artifact: {artifact_id}")

            current_status = row["status"]

            if new_status != current_status:
                if new_status not in ARTIFACT_TRANSITIONS[current_status]:
                    raise ValueError(
                        f"Invalid artifact transition: {current_status} -> {new_status}"
                    )

                connection.execute(
                    """
                    UPDATE artifacts
                    SET status = ?, updated_at = ?
                    WHERE id = ?
                    """,
                    (new_status, _timestamp(), artifact_id),
                )

        return self.get_artifact(artifact_id)

    def mark_stale(self, artifact_id: str) -> ArtifactRecord:
        """Mark an artifact as requiring regeneration or review."""

        return self.set_status(artifact_id, "stale")

    def validate_artifact(
        self,
        artifact_id: str,
        payload: dict[str, Any],
        contract: ValidationContract,
    ) -> ValidationResult:
        """Validate a payload and persist its validation result.

        A successful validation moves a registered, stale, or rejected
        artifact to ``validated``. A failed validation moves it to
        ``rejected``. Validation never grants approval.
        """

        issues_json: str
        result: ValidationResult

        # The artifact lookup, type check, validation, history insert, and
        # lifecycle update are one serialized write transaction. This
        # prevents a concurrent status change from being overwritten by a
        # validation decision based on an older status.
        with self._connection(write=True) as connection:
            row = connection.execute(
                "SELECT * FROM artifacts WHERE id = ?",
                (artifact_id,),
            ).fetchone()

            if row is None:
                raise KeyError(f"Unknown artifact: {artifact_id}")

            artifact = self._artifact_from_row(row)

            if artifact.artifact_type != contract.artifact_type:
                raise ValueError(
                    "Validation contract artifact type does not match "
                    f"the registered artifact type: {artifact.artifact_type}"
                )

            result = validate_payload(payload, contract)
            issues_json = _json_dump([issue.to_dict() for issue in result.issues])

            connection.execute(
                """
                INSERT INTO artifact_validations (
                    artifact_id,
                    contract_id,
                    passed,
                    issues,
                    checked_at
                )
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    artifact_id,
                    contract.id,
                    int(result.passed),
                    issues_json,
                    result.checked_at,
                ),
            )

            next_status = "validated" if result.passed else "rejected"

            # Revalidation does not silently revoke an existing approval
            # when the artifact still passes its contract.
            if artifact.status != "approved" or not result.passed:
                connection.execute(
                    """
                    UPDATE artifacts
                    SET status = ?, updated_at = ?
                    WHERE id = ?
                    """,
                    (next_status, _timestamp(), artifact_id),
                )

        return result

    def validation_history(
        self,
        artifact_id: str,
    ) -> list[ArtifactValidationRecord]:
        """Return validation attempts in creation order."""

        self.get_artifact(artifact_id)

        with self._connection() as connection:
            rows = connection.execute(
                """
                SELECT *
                FROM artifact_validations
                WHERE artifact_id = ?
                ORDER BY id
                """,
                (artifact_id,),
            ).fetchall()

        records: list[ArtifactValidationRecord] = []

        for row in rows:
            issue_data = json.loads(row["issues"])
            issues = tuple(ValidationIssue(**issue) for issue in issue_data)

            records.append(
                ArtifactValidationRecord(
                    id=row["id"],
                    artifact_id=row["artifact_id"],
                    contract_id=row["contract_id"],
                    passed=bool(row["passed"]),
                    issues=issues,
                    checked_at=row["checked_at"],
                )
            )

        return records
