"""Stable, transport-independent application error types."""

from __future__ import annotations

from typing import Any


class WCEApplicationError(Exception):
    """Base exception for errors exposed by application services.

    The error code and resource metadata are intended to be stable across
    application interfaces. The original exception should be preserved through
    normal Python exception chaining when translating lower-level failures.
    """

    default_code = "application_error"

    def __init__(
        self,
        message: str,
        *,
        code: str | None = None,
        resource_type: str | None = None,
        resource_id: str | None = None,
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(message)

        selected_code = self.default_code if code is None else code.strip()
        if not selected_code:
            raise ValueError("Application error codes cannot be empty.")

        self.code = selected_code
        self.message = message
        self.resource_type = resource_type
        self.resource_id = resource_id
        self.details = dict(details or {})

    def to_dict(self) -> dict[str, Any]:
        """Return the stable, JSON-compatible error representation."""

        return {
            "code": self.code,
            "message": self.message,
            "resource_type": self.resource_type,
            "resource_id": self.resource_id,
            "details": dict(self.details),
        }


class ApplicationValidationError(WCEApplicationError):
    """An application operation received invalid input."""

    default_code = "validation_error"


class ResourceNotFoundError(WCEApplicationError):
    """A requested application resource does not exist."""

    default_code = "not_found"


class ResourceConflictError(WCEApplicationError):
    """An operation conflicts with the current resource state."""

    default_code = "conflict"


class ApplicationContextError(WCEApplicationError):
    """The application cannot establish or use its required context."""

    default_code = "context_error"


class StorageError(WCEApplicationError):
    """An application operation failed while accessing managed storage."""

    default_code = "storage_error"


class PersistenceError(WCEApplicationError):
    """An application operation failed while accessing persistent records."""

    default_code = "persistence_error"


class ApplicationOperationError(WCEApplicationError):
    """An application operation failed for another controlled reason."""

    default_code = "operation_error"
