"""Structured artifact validation tests."""

from __future__ import annotations

import pytest

from worldengine.validation import (
    ValidationContract,
    validate_payload,
)


def test_valid_payload_passes_contract() -> None:
    contract = ValidationContract(
        id="terrain-v1",
        artifact_type="terrain-specification",
        required_fields=("region_id", "elevation_min_m", "elevation_max_m"),
        field_types={
            "region_id": "string",
            "elevation_min_m": "number",
            "elevation_max_m": "number",
        },
        numeric_ranges={
            "elevation_min_m": (-500, 9000),
            "elevation_max_m": (-500, 12000),
        },
        non_empty_strings=("region_id",),
    )

    result = validate_payload(
        {
            "region_id": "northern-highlands",
            "elevation_min_m": 800,
            "elevation_max_m": 3200,
        },
        contract,
    )

    assert result.passed is True
    assert result.issues == ()


def test_missing_required_field_fails_contract() -> None:
    contract = ValidationContract(
        id="required-fields",
        artifact_type="world-manifest",
        required_fields=("world_id", "regions"),
    )

    result = validate_payload(
        {"world_id": "example-world"},
        contract,
    )

    assert result.passed is False
    assert any(
        issue.path == "regions" and issue.message == "Required field is missing."
        for issue in result.issues
    )


def test_incorrect_field_type_fails_contract() -> None:
    contract = ValidationContract(
        id="field-types",
        artifact_type="terrain-specification",
        field_types={
            "elevation": "number",
            "region_id": "string",
        },
    )

    result = validate_payload(
        {
            "elevation": "high",
            "region_id": "north",
        },
        contract,
    )

    assert result.passed is False
    assert any(issue.path == "elevation" for issue in result.issues)


def test_boolean_is_not_accepted_as_integer_or_number() -> None:
    contract = ValidationContract(
        id="numeric-types",
        artifact_type="test",
        field_types={
            "count": "integer",
            "height": "number",
        },
    )

    result = validate_payload(
        {
            "count": True,
            "height": False,
        },
        contract,
    )

    assert result.passed is False
    assert len(result.issues) == 2


def test_numeric_range_rejects_values_below_minimum() -> None:
    contract = ValidationContract(
        id="minimum",
        artifact_type="terrain-specification",
        numeric_ranges={"elevation": (0, 5000)},
    )

    result = validate_payload(
        {"elevation": -100},
        contract,
    )

    assert result.passed is False
    assert any("below the minimum" in issue.message for issue in result.issues)


def test_numeric_range_rejects_values_above_maximum() -> None:
    contract = ValidationContract(
        id="maximum",
        artifact_type="terrain-specification",
        numeric_ranges={"elevation": (0, 5000)},
    )

    result = validate_payload(
        {"elevation": 6000},
        contract,
    )

    assert result.passed is False
    assert any("exceeds the maximum" in issue.message for issue in result.issues)


def test_non_finite_numbers_are_rejected() -> None:
    contract = ValidationContract(
        id="finite-number",
        artifact_type="test",
        numeric_ranges={"value": (0, 10)},
    )

    result = validate_payload(
        {"value": float("inf")},
        contract,
    )

    assert result.passed is False


def test_allowed_values_are_enforced() -> None:
    contract = ValidationContract(
        id="biome-values",
        artifact_type="region-environment",
        allowed_values={
            "biome": ("forest", "desert", "grassland"),
        },
    )

    result = validate_payload(
        {"biome": "volcanic"},
        contract,
    )

    assert result.passed is False
    assert result.issues[0].path == "biome"


def test_nested_field_paths_are_supported() -> None:
    contract = ValidationContract(
        id="nested-fields",
        artifact_type="structure",
        required_fields=("dimensions.width",),
        field_types={"dimensions.width": "number"},
        numeric_ranges={"dimensions.width": (0.1, 1000)},
    )

    valid = validate_payload(
        {"dimensions": {"width": 25.5}},
        contract,
    )
    invalid = validate_payload(
        {"dimensions": {"width": -1}},
        contract,
    )

    assert valid.passed is True
    assert invalid.passed is False


def test_empty_required_string_can_be_rejected() -> None:
    contract = ValidationContract(
        id="non-empty",
        artifact_type="character",
        required_fields=("name",),
        field_types={"name": "string"},
        non_empty_strings=("name",),
    )

    result = validate_payload(
        {"name": "   "},
        contract,
    )

    assert result.passed is False
    assert any("cannot be empty" in issue.message for issue in result.issues)


def test_payload_must_be_a_mapping() -> None:
    contract = ValidationContract(
        id="mapping",
        artifact_type="test",
    )

    with pytest.raises(TypeError, match="must be a mapping"):
        validate_payload(["not", "a", "mapping"], contract)


def test_contract_rejects_unknown_field_type() -> None:
    with pytest.raises(ValueError, match="Unsupported field type"):
        ValidationContract(
            id="bad-type",
            artifact_type="test",
            field_types={"value": "decimal"},
        )


def test_contract_rejects_invalid_numeric_range() -> None:
    with pytest.raises(ValueError, match="minimum exceeds maximum"):
        ValidationContract(
            id="bad-range",
            artifact_type="test",
            numeric_ranges={"value": (10, 1)},
        )
