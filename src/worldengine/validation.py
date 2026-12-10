"""Reusable validation contracts for structured construction artifacts."""

from __future__ import annotations

import math
from collections.abc import Mapping
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from typing import Any

SUPPORTED_FIELD_TYPES = {
    "string",
    "integer",
    "number",
    "boolean",
    "object",
    "array",
    "null",
}


@dataclass(frozen=True)
class ValidationContract:
    """Declarative requirements for one artifact type.

    Field paths use dot notation for nested dictionaries, for example
    ``dimensions.width``.
    """

    id: str
    artifact_type: str
    required_fields: tuple[str, ...] = ()
    field_types: Mapping[str, str] = field(default_factory=dict)
    numeric_ranges: Mapping[str, tuple[float | None, float | None]] = field(default_factory=dict)
    allowed_values: Mapping[str, tuple[Any, ...]] = field(default_factory=dict)
    non_empty_strings: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        if not self.id.strip():
            raise ValueError("Validation contract ID cannot be empty.")

        if not self.artifact_type.strip():
            raise ValueError("Validation contract artifact type cannot be empty.")

        paths = (
            list(self.required_fields)
            + list(self.field_types)
            + list(self.numeric_ranges)
            + list(self.allowed_values)
            + list(self.non_empty_strings)
        )

        if any(not path.strip() for path in paths):
            raise ValueError("Validation contract field paths cannot be empty.")

        for path, expected_type in self.field_types.items():
            if expected_type not in SUPPORTED_FIELD_TYPES:
                raise ValueError(f"Unsupported field type for {path!r}: {expected_type}")

        for path, bounds in self.numeric_ranges.items():
            if len(bounds) != 2:
                raise ValueError(
                    f"Numeric range for {path!r} must contain minimum and maximum values."
                )

            minimum, maximum = bounds

            if minimum is not None and maximum is not None and minimum > maximum:
                raise ValueError(f"Numeric range minimum exceeds maximum for {path!r}.")

        for path, values in self.allowed_values.items():
            if not values:
                raise ValueError(f"Allowed values for {path!r} cannot be empty.")


@dataclass(frozen=True)
class ValidationIssue:
    """One failed validation check."""

    path: str
    message: str
    expected: str | None = None
    actual: str | None = None

    def to_dict(self) -> dict[str, Any]:
        """Return a JSON-compatible representation."""

        return asdict(self)


@dataclass(frozen=True)
class ValidationResult:
    """Result of applying a validation contract to an artifact."""

    contract_id: str
    artifact_type: str
    passed: bool
    checked_at: str
    issues: tuple[ValidationIssue, ...]

    def to_dict(self) -> dict[str, Any]:
        """Return a JSON-compatible representation."""

        return {
            "contract_id": self.contract_id,
            "artifact_type": self.artifact_type,
            "passed": self.passed,
            "checked_at": self.checked_at,
            "issues": [issue.to_dict() for issue in self.issues],
        }


def _resolve_field(
    payload: Mapping[str, Any],
    path: str,
) -> tuple[bool, Any]:
    """Resolve a dot-separated field path."""

    current: Any = payload

    for segment in path.split("."):
        if not isinstance(current, Mapping) or segment not in current:
            return False, None

        current = current[segment]

    return True, current


def _matches_type(value: Any, expected_type: str) -> bool:
    """Check a value against a supported contract type."""

    if expected_type == "string":
        return isinstance(value, str)

    if expected_type == "integer":
        return isinstance(value, int) and not isinstance(value, bool)

    if expected_type == "number":
        return (
            isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)
        )

    if expected_type == "boolean":
        return isinstance(value, bool)

    if expected_type == "object":
        return isinstance(value, Mapping)

    if expected_type == "array":
        return isinstance(value, list)

    if expected_type == "null":
        return value is None

    return False


def validate_payload(
    payload: Mapping[str, Any],
    contract: ValidationContract,
) -> ValidationResult:
    """Validate a structured artifact payload against a contract.

    The validator reports all detectable issues rather than stopping at
    the first failure. It does not modify the supplied payload.
    """

    if not isinstance(payload, Mapping):
        raise TypeError("Artifact payload must be a mapping.")

    issues: list[ValidationIssue] = []

    def add_issue(
        path: str,
        message: str,
        expected: str | None = None,
        actual: str | None = None,
    ) -> None:
        issues.append(
            ValidationIssue(
                path=path,
                message=message,
                expected=expected,
                actual=actual,
            )
        )

    for path in contract.required_fields:
        exists, _ = _resolve_field(payload, path)

        if not exists:
            add_issue(
                path,
                "Required field is missing.",
                expected="present",
                actual="missing",
            )

    for path, expected_type in contract.field_types.items():
        exists, value = _resolve_field(payload, path)

        if not exists:
            continue

        if not _matches_type(value, expected_type):
            add_issue(
                path,
                "Field has an incorrect type.",
                expected=expected_type,
                actual=type(value).__name__,
            )

    for path in contract.non_empty_strings:
        exists, value = _resolve_field(payload, path)

        if exists and isinstance(value, str) and not value.strip():
            add_issue(
                path,
                "String field cannot be empty.",
                expected="non-empty string",
                actual="empty string",
            )

    for path, bounds in contract.numeric_ranges.items():
        exists, value = _resolve_field(payload, path)

        if not exists:
            continue

        if (
            not isinstance(value, (int, float))
            or isinstance(value, bool)
            or not math.isfinite(value)
        ):
            add_issue(
                path,
                "Field must contain a finite number.",
                expected="finite number",
                actual=type(value).__name__,
            )
            continue

        minimum, maximum = bounds

        if minimum is not None and value < minimum:
            add_issue(
                path,
                f"Value is below the minimum of {minimum}.",
                expected=f">= {minimum}",
                actual=str(value),
            )

        if maximum is not None and value > maximum:
            add_issue(
                path,
                f"Value exceeds the maximum of {maximum}.",
                expected=f"<= {maximum}",
                actual=str(value),
            )

    for path, allowed in contract.allowed_values.items():
        exists, value = _resolve_field(payload, path)

        if exists and value not in allowed:
            add_issue(
                path,
                "Value is not in the permitted set.",
                expected=repr(list(allowed)),
                actual=repr(value),
            )

    return ValidationResult(
        contract_id=contract.id,
        artifact_type=contract.artifact_type,
        passed=not issues,
        checked_at=datetime.now(UTC).isoformat(),
        issues=tuple(issues),
    )
