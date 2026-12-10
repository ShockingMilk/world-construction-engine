"""Artifact registry, provenance, and validation persistence tests."""

from __future__ import annotations

from pathlib import Path

import pytest

from worldengine.artifacts import ArtifactStore
from worldengine.validation import ValidationContract


def _register(store: ArtifactStore):
    return store.register_artifact(
        plan_id="example-world-abc123",
        step_id="region:example-world:northern-highlands:terrain",
        artifact_type="terrain-specification",
        relative_path="generated/terrain/northern-highlands.json",
        source_fingerprint="a" * 64,
        sha256_digest="b" * 64,
        media_type="application/json",
        provenance={
            "generator_type": "procedural",
            "generator_id": "example-generator",
            "generator_version": "1.0",
            "source_blueprint_id": "example-world",
            "parameters": {"seed": 42},
        },
        metadata={"region_id": "northern-highlands"},
    )


def _contract() -> ValidationContract:
    return ValidationContract(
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
    )


def test_artifact_registration_persists_metadata(tmp_path: Path) -> None:
    database = tmp_path / "state" / "wce.sqlite3"
    store = ArtifactStore(database)

    artifact = _register(store)

    assert artifact.status == "registered"
    assert artifact.relative_path == ("generated/terrain/northern-highlands.json")
    assert artifact.sha256 == "b" * 64
    assert artifact.provenance["generator_id"] == "example-generator"
    assert artifact.metadata["region_id"] == "northern-highlands"


def test_artifact_survives_store_recreation(tmp_path: Path) -> None:
    database = tmp_path / "wce.sqlite3"

    first_store = ArtifactStore(database)
    created = _register(first_store)

    second_store = ArtifactStore(database)
    loaded = second_store.get_artifact(created.id)

    assert loaded.id == created.id
    assert loaded.plan_id == created.plan_id
    assert loaded.provenance == created.provenance


def test_artifact_listing_supports_filters(tmp_path: Path) -> None:
    store = ArtifactStore(tmp_path / "wce.sqlite3")

    first = _register(store)
    _register(store)

    assert len(store.list_artifacts()) == 2
    assert len(store.list_artifacts(plan_id=first.plan_id)) == 2
    assert len(store.list_artifacts(status="registered")) == 2
    assert len(store.list_artifacts(step_id=first.step_id)) == 2


def test_artifact_rejects_absolute_path(tmp_path: Path) -> None:
    store = ArtifactStore(tmp_path / "wce.sqlite3")

    with pytest.raises(ValueError, match="must be relative"):
        store.register_artifact(
            plan_id="plan",
            step_id="step",
            artifact_type="test",
            relative_path="/absolute/file.json",
            source_fingerprint="a" * 64,
            provenance={},
        )


def test_artifact_rejects_parent_directory_traversal(tmp_path: Path) -> None:
    store = ArtifactStore(tmp_path / "wce.sqlite3")

    with pytest.raises(ValueError, match="cannot traverse"):
        store.register_artifact(
            plan_id="plan",
            step_id="step",
            artifact_type="test",
            relative_path="generated/../../outside.json",
            source_fingerprint="a" * 64,
            provenance={},
        )


def test_artifact_rejects_invalid_fingerprint(tmp_path: Path) -> None:
    store = ArtifactStore(tmp_path / "wce.sqlite3")

    with pytest.raises(ValueError, match="SHA-256"):
        store.register_artifact(
            plan_id="plan",
            step_id="step",
            artifact_type="test",
            relative_path="generated/file.json",
            source_fingerprint="not-a-fingerprint",
            provenance={},
        )


def test_artifact_rejects_invalid_artifact_hash(tmp_path: Path) -> None:
    store = ArtifactStore(tmp_path / "wce.sqlite3")

    with pytest.raises(ValueError, match="Artifact SHA-256"):
        store.register_artifact(
            plan_id="plan",
            step_id="step",
            artifact_type="test",
            relative_path="generated/file.json",
            source_fingerprint="a" * 64,
            sha256_digest="invalid",
            provenance={},
        )


def test_successful_validation_updates_artifact_status(
    tmp_path: Path,
) -> None:
    store = ArtifactStore(tmp_path / "wce.sqlite3")
    artifact = _register(store)

    result = store.validate_artifact(
        artifact.id,
        {
            "region_id": "northern-highlands",
            "elevation_min_m": 800,
            "elevation_max_m": 3200,
        },
        _contract(),
    )

    updated = store.get_artifact(artifact.id)

    assert result.passed is True
    assert updated.status == "validated"


def test_failed_validation_rejects_artifact(
    tmp_path: Path,
) -> None:
    store = ArtifactStore(tmp_path / "wce.sqlite3")
    artifact = _register(store)

    result = store.validate_artifact(
        artifact.id,
        {
            "region_id": "northern-highlands",
            "elevation_min_m": 800,
            "elevation_max_m": 15000,
        },
        _contract(),
    )

    updated = store.get_artifact(artifact.id)

    assert result.passed is False
    assert updated.status == "rejected"


def test_validation_contract_must_match_artifact_type(
    tmp_path: Path,
) -> None:
    store = ArtifactStore(tmp_path / "wce.sqlite3")
    artifact = _register(store)

    wrong_contract = ValidationContract(
        id="wrong-type",
        artifact_type="character-model",
    )

    with pytest.raises(ValueError, match="does not match"):
        store.validate_artifact(
            artifact.id,
            {},
            wrong_contract,
        )


def test_validation_history_is_persisted(tmp_path: Path) -> None:
    store = ArtifactStore(tmp_path / "wce.sqlite3")
    artifact = _register(store)

    store.validate_artifact(
        artifact.id,
        {"region_id": "north"},
        _contract(),
    )
    store.validate_artifact(
        artifact.id,
        {
            "region_id": "north",
            "elevation_min_m": 100,
            "elevation_max_m": 500,
        },
        _contract(),
    )

    history = store.validation_history(artifact.id)

    assert len(history) == 2
    assert history[0].passed is False
    assert history[1].passed is True
    assert history[0].contract_id == "terrain-v1"


def test_validation_does_not_automatically_approve(
    tmp_path: Path,
) -> None:
    store = ArtifactStore(tmp_path / "wce.sqlite3")
    artifact = _register(store)

    store.validate_artifact(
        artifact.id,
        {
            "region_id": "north",
            "elevation_min_m": 100,
            "elevation_max_m": 500,
        },
        _contract(),
    )

    assert store.get_artifact(artifact.id).status == "validated"


def test_only_validated_artifacts_can_be_approved(
    tmp_path: Path,
) -> None:
    store = ArtifactStore(tmp_path / "wce.sqlite3")
    artifact = _register(store)

    with pytest.raises(ValueError, match="Invalid artifact transition"):
        store.set_status(artifact.id, "approved")

    store.validate_artifact(
        artifact.id,
        {
            "region_id": "north",
            "elevation_min_m": 100,
            "elevation_max_m": 500,
        },
        _contract(),
    )

    approved = store.set_status(artifact.id, "approved")

    assert approved.status == "approved"


def test_approved_artifact_can_be_marked_stale(
    tmp_path: Path,
) -> None:
    store = ArtifactStore(tmp_path / "wce.sqlite3")
    artifact = _register(store)

    store.validate_artifact(
        artifact.id,
        {
            "region_id": "north",
            "elevation_min_m": 100,
            "elevation_max_m": 500,
        },
        _contract(),
    )
    store.set_status(artifact.id, "approved")

    stale = store.mark_stale(artifact.id)

    assert stale.status == "stale"


def test_unknown_artifact_raises_key_error(tmp_path: Path) -> None:
    store = ArtifactStore(tmp_path / "wce.sqlite3")

    with pytest.raises(KeyError, match="Unknown artifact"):
        store.get_artifact("does-not-exist")
