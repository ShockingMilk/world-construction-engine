"""Project and asset application service tests."""

from __future__ import annotations

import hashlib
from pathlib import Path

import pytest

from worldengine.application import create_application_context
from worldengine.projects.manifest import load_project_manifest


def test_project_create_open_update_and_validate(settings, tmp_path: Path) -> None:
    context = create_application_context(settings)
    project_path = tmp_path / "sample-project"

    created = context.project_service.create(
        project_path,
        name="Sample Project",
        description="Project service test.",
    )

    assert created.available
    assert created.name == "Sample Project"
    assert (project_path / "wce-project.yaml").is_file()

    opened = context.project_service.open(project_path)
    assert opened.project_id == created.project_id

    updated = context.project_service.update(
        created.project_id,
        name="Updated Project",
        description="Updated description.",
    )

    assert updated.name == "Updated Project"
    assert updated.description == "Updated description."

    validation = context.project_service.validate(created.project_id)
    assert validation["valid"] is True
    assert validation["errors"] == []


def test_project_identity_survives_directory_move(settings, tmp_path: Path) -> None:
    context = create_application_context(settings)
    original = tmp_path / "original"
    moved = tmp_path / "moved"

    created = context.project_service.create(
        original,
        name="Movable Project",
    )

    original.rename(moved)
    reopened = context.project_service.open(moved)

    assert reopened.project_id == created.project_id
    assert reopened.project_path == str(moved.resolve())


def test_project_creation_rejects_nonempty_directory(
    settings,
    tmp_path: Path,
) -> None:
    context = create_application_context(settings)
    project_path = tmp_path / "not-empty"
    project_path.mkdir()
    (project_path / "keep.txt").write_text("preserve", encoding="utf-8")

    with pytest.raises(FileExistsError):
        context.project_service.create(
            project_path,
            name="Should Not Replace",
        )

    assert (project_path / "keep.txt").read_text(encoding="utf-8") == "preserve"


def test_project_manifest_rejects_unsafe_blueprint_directory(
    settings,
    tmp_path: Path,
) -> None:
    context = create_application_context(settings)
    project_path = tmp_path / "unsafe-project"

    context.project_service.create(
        project_path,
        name="Unsafe Project",
    )

    manifest_path = project_path / "wce-project.yaml"
    content = manifest_path.read_text(encoding="utf-8")
    content = content.replace("directory: blueprints", "directory: ../outside")
    manifest_path.write_text(content, encoding="utf-8")

    with pytest.raises(ValueError):
        load_project_manifest(project_path)


def test_asset_import_catalog_and_integrity(settings, tmp_path: Path) -> None:
    context = create_application_context(settings)
    project_path = tmp_path / "asset-project"

    project = context.project_service.create(
        project_path,
        name="Asset Project",
    )

    source = tmp_path / "reference.txt"
    source.write_text("A useful reference asset.", encoding="utf-8")

    asset = context.asset_service.import_file(
        project.project_id,
        source,
        description="Test reference file.",
        tags=["reference", "test"],
    )

    assert asset.available
    assert asset.project_id == project.project_id
    assert asset.relative_path.startswith("imported/")
    assert asset.size_bytes == source.stat().st_size
    assert asset.sha256 == hashlib.sha256(source.read_bytes()).hexdigest()

    verification = context.asset_service.verify(asset.id)
    assert verification["available"] is True
    assert verification["valid"] is True

    retrieved = context.asset_service.get(asset.id)
    assert retrieved.id == asset.id
    assert retrieved.available


def test_asset_search_is_scoped_to_project(settings, tmp_path: Path) -> None:
    context = create_application_context(settings)

    first = context.project_service.create(
        tmp_path / "first",
        name="First Project",
    )
    second = context.project_service.create(
        tmp_path / "second",
        name="Second Project",
    )

    source = tmp_path / "shared.txt"
    source.write_text("shared source", encoding="utf-8")

    first_asset = context.asset_service.import_file(
        first.project_id,
        source,
        name="First Reference",
        tags=["reference"],
    )
    context.asset_service.import_file(
        second.project_id,
        source,
        name="Second Reference",
        tags=["reference"],
    )

    results = context.asset_service.list(
        first.project_id,
        tag="reference",
    )

    assert [record.id for record in results] == [first_asset.id]


def test_asset_integrity_detects_modified_file(settings, tmp_path: Path) -> None:
    context = create_application_context(settings)
    project = context.project_service.create(
        tmp_path / "integrity-project",
        name="Integrity Project",
    )

    source = tmp_path / "original.txt"
    source.write_text("original content", encoding="utf-8")

    asset = context.asset_service.import_file(project.project_id, source)

    manifest = load_project_manifest(project.project_path)
    stored_path = context.project_storage.resolve_asset(
        project.project_path,
        manifest,
        asset.relative_path,
    )
    stored_path.write_text("modified content", encoding="utf-8")

    verification = context.asset_service.verify(asset.id)

    assert verification["available"] is True
    assert verification["valid"] is False


def test_asset_removal_preserves_file_by_default(settings, tmp_path: Path) -> None:
    context = create_application_context(settings)
    project = context.project_service.create(
        tmp_path / "remove-project",
        name="Removal Project",
    )

    source = tmp_path / "preserve.txt"
    source.write_text("keep this file", encoding="utf-8")

    asset = context.asset_service.import_file(project.project_id, source)
    manifest = load_project_manifest(project.project_path)
    stored_path = context.project_storage.resolve_asset(
        project.project_path,
        manifest,
        asset.relative_path,
    )

    context.asset_service.remove(asset.id)

    assert stored_path.is_file()
    assert "keep this file" == stored_path.read_text(encoding="utf-8")


def test_asset_removal_can_delete_managed_file(settings, tmp_path: Path) -> None:
    context = create_application_context(settings)
    project = context.project_service.create(
        tmp_path / "delete-project",
        name="Delete Project",
    )

    source = tmp_path / "delete-me.txt"
    source.write_text("delete this managed copy", encoding="utf-8")

    asset = context.asset_service.import_file(project.project_id, source)
    manifest = load_project_manifest(project.project_path)
    stored_path = context.project_storage.resolve_asset(
        project.project_path,
        manifest,
        asset.relative_path,
    )

    context.asset_service.remove(asset.id, delete_file=True)

    assert not stored_path.exists()
    with pytest.raises(KeyError):
        context.asset_service.get(asset.id)


def test_project_and_asset_services_are_cached(settings) -> None:
    context = create_application_context(settings)

    assert context.project_service is context.project_service
    assert context.asset_service is context.asset_service
