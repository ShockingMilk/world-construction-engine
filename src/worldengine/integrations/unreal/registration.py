"""Idempotent registration helpers for Unreal generation results."""

from __future__ import annotations

from typing import Any


def find_registered_result_assets(
    asset_service: Any,
    project_id: str,
    expected_metadata: dict[str, Any],
) -> list[Any]:
    """Find and verify existing assets for one Unreal result identity.

    Multiple matching records are returned rather than modified or removed.
    Every matching record must have consistent identity metadata and pass
    its managed-file integrity check.
    """

    result_id = expected_metadata.get("result_id")
    if not isinstance(result_id, str) or not result_id:
        raise ValueError("A valid Unreal result ID is required.")

    records = asset_service.list(
        project_id,
        category="generated",
        tag="unreal",
    )

    matches = [record for record in records if record.metadata.get("result_id") == result_id]

    if not matches:
        return []

    identity_fields = (
        "integration",
        "result_format_id",
        "result_format_version",
        "result_id",
        "source_export_id",
        "blueprint_id",
        "blueprint_fingerprint",
        "unreal_engine_version",
        "wcebridge_version",
        "level_package",
        "generated_actor_count",
    )

    for record in matches:
        for field in identity_fields:
            expected = expected_metadata.get(field)
            actual = record.metadata.get(field)

            if actual != expected:
                raise ValueError(
                    "An existing generated asset uses Unreal result ID "
                    f"{result_id}, but its {field} metadata conflicts with "
                    "the validated result. No new asset was registered."
                )

        verification = asset_service.verify(record.id)

        if not verification.get("valid", False):
            raise ValueError(
                "An existing asset for Unreal result ID "
                f"{result_id} failed its managed-file integrity check. "
                "No duplicate asset was registered."
            )

    return sorted(matches, key=lambda record: record.id)
