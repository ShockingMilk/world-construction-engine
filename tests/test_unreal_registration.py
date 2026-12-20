"""Tests for idempotent Unreal result asset registration."""

from __future__ import annotations

from types import SimpleNamespace

import pytest

from worldengine.integrations.unreal.registration import (
    find_registered_result_assets,
)

METADATA = {
    "integration": "unreal",
    "result_format_id": "wce.unreal.result",
    "result_format_version": "1.0.0",
    "result_id": "a" * 64,
    "source_export_id": "b" * 64,
    "blueprint_id": "test-world",
    "blueprint_fingerprint": "c" * 64,
    "unreal_engine_version": "5.9.0",
    "wcebridge_version": "0.1.0",
    "level_package": "/Game/Maps/Main",
    "generated_actor_count": 2,
}


class FakeAssetService:
    def __init__(self, records):
        self.records = records
        self.verified = []

    def list(self, project_id, **kwargs):
        assert project_id == "project-123"
        assert kwargs == {
            "category": "generated",
            "tag": "unreal",
        }
        return self.records

    def verify(self, asset_id):
        self.verified.append(asset_id)
        return {
            "valid": True,
            "available": True,
        }


def _record(
    asset_id: str,
    *,
    metadata=None,
):
    return SimpleNamespace(
        id=asset_id,
        relative_path=f"generated/{asset_id}.json",
        metadata=dict(METADATA if metadata is None else metadata),
    )


def test_no_existing_result_returns_empty_list():
    service = FakeAssetService([])

    assert (
        find_registered_result_assets(
            service,
            "project-123",
            METADATA,
        )
        == []
    )

    assert service.verified == []


def test_existing_result_is_reused_without_duplicate():
    record = _record("asset-123")
    service = FakeAssetService([record])

    matches = find_registered_result_assets(
        service,
        "project-123",
        METADATA,
    )

    assert matches == [record]
    assert service.verified == ["asset-123"]


def test_legacy_duplicate_records_are_preserved_and_returned():
    first = _record("asset-123")
    second = _record("asset-456")
    service = FakeAssetService([second, first])

    matches = find_registered_result_assets(
        service,
        "project-123",
        METADATA,
    )

    assert [record.id for record in matches] == [
        "asset-123",
        "asset-456",
    ]
    assert service.verified == ["asset-456", "asset-123"]


def test_conflicting_metadata_rejects_registration():
    conflicting = dict(METADATA)
    conflicting["blueprint_fingerprint"] = "d" * 64

    service = FakeAssetService([_record("asset-123", metadata=conflicting)])

    with pytest.raises(ValueError, match="metadata conflicts"):
        find_registered_result_assets(
            service,
            "project-123",
            METADATA,
        )


def test_invalid_existing_asset_rejects_registration():
    record = _record("asset-123")

    class InvalidAssetService(FakeAssetService):
        def verify(self, asset_id):
            return {
                "valid": False,
                "available": False,
            }

    service = InvalidAssetService([record])

    with pytest.raises(ValueError, match="integrity check"):
        find_registered_result_assets(
            service,
            "project-123",
            METADATA,
        )


def test_missing_result_identity_is_rejected():
    service = FakeAssetService([])
    metadata = dict(METADATA)
    metadata.pop("result_id")

    with pytest.raises(ValueError, match="result ID"):
        find_registered_result_assets(
            service,
            "project-123",
            metadata,
        )
