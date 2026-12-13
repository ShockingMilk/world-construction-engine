"""Concurrency and rollback tests for persistence-backed services."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Barrier

import pytest

from worldengine.application import create_application_context
from worldengine.artifacts import ArtifactStore
from worldengine.assets.catalog import AssetCatalog
from worldengine.projects.manifest import load_project_manifest
from worldengine.projects.store import ProjectStore


def test_concurrent_artifact_transitions_are_serialized(
    tmp_path: Path,
) -> None:
    database = tmp_path / "artifacts.sqlite3"
    first_store = ArtifactStore(database)
    second_store = ArtifactStore(database)

    artifact = first_store.register_artifact(
        plan_id="plan-1",
        step_id="step-1",
        artifact_type="world",
        relative_path="artifacts/world.yaml",
        source_fingerprint="a" * 64,
        provenance={"source": "test"},
    )

    barrier = Barrier(2)

    def transition(store: ArtifactStore, status: str) -> str:
        barrier.wait()

        try:
            return f"accepted:{store.set_status(artifact.id, status).status}"
        except ValueError:
            return "transition-rejected"

    with ThreadPoolExecutor(max_workers=2) as executor:
        first = executor.submit(
            transition,
            first_store,
            "validated",
        )
        second = executor.submit(
            transition,
            second_store,
            "rejected",
        )

        results = [first.result(), second.result()]

    accepted_count = sum(result.startswith("accepted:") for result in results)

    assert accepted_count in {1, 2}
    assert results.count("transition-rejected") == 2 - accepted_count

    final_record = first_store.get_artifact(artifact.id)
    assert final_record.status == "rejected"


def test_concurrent_asset_metadata_updates_preserve_both_changes(
    settings,
    tmp_path: Path,
) -> None:
    context = create_application_context(settings)

    project = context.project_service.create(
        tmp_path / "asset-project",
        name="Asset Transaction Project",
    )

    source = tmp_path / "reference.txt"
    source.write_text("transaction test", encoding="utf-8")

    asset = context.asset_service.import_file(
        project.project_id,
        source,
        name="Original name",
        description="Original description",
        tags=["original"],
    )

    database = context.asset_catalog.database_path
    first_catalog = AssetCatalog(database)
    second_catalog = AssetCatalog(database)
    barrier = Barrier(2)

    def update_description() -> None:
        barrier.wait()
        first_catalog.update_metadata(
            asset.id,
            description="Updated description",
        )

    def update_tags() -> None:
        barrier.wait()
        second_catalog.update_metadata(
            asset.id,
            tags=["concurrent", "updated"],
        )

    with ThreadPoolExecutor(max_workers=2) as executor:
        first = executor.submit(update_description)
        second = executor.submit(update_tags)
        first.result()
        second.result()

    updated = first_catalog.get(asset.id)

    assert updated.description == "Updated description"
    assert updated.tags == ["concurrent", "updated"]


def test_concurrent_project_registration_is_insert_only(
    settings,
    tmp_path: Path,
) -> None:
    context = create_application_context(settings)

    project_path = tmp_path / "registration-project"
    project = context.project_service.create(
        project_path,
        name="Registration Project",
    )
    manifest = load_project_manifest(project_path)

    database = tmp_path / "independent-projects.sqlite3"
    first_store = ProjectStore(database)
    second_store = ProjectStore(database)
    barrier = Barrier(2)

    def register(store: ProjectStore) -> str:
        barrier.wait()

        try:
            store.register_new(manifest, project_path)
            return "registered"
        except ValueError:
            return "rejected"

    with ThreadPoolExecutor(max_workers=2) as executor:
        first = executor.submit(register, first_store)
        second = executor.submit(register, second_store)
        results = [first.result(), second.result()]

    assert results.count("registered") == 1
    assert results.count("rejected") == 1

    registered = first_store.get(project.project_id)
    assert Path(registered.project_path) == project_path.resolve()
    assert len(first_store.list()) == 1


def test_asset_delete_restores_file_when_catalog_removal_fails(
    settings,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    context = create_application_context(settings)

    project = context.project_service.create(
        tmp_path / "delete-rollback-project",
        name="Delete Rollback Project",
    )

    source = tmp_path / "rollback.txt"
    source.write_text("preserve this content", encoding="utf-8")

    asset = context.asset_service.import_file(
        project.project_id,
        source,
    )

    manifest = load_project_manifest(project.project_path)
    managed_path = context.project_storage.resolve_asset(
        project.project_path,
        manifest,
        asset.relative_path,
    )

    def fail_remove(_asset_id: str) -> None:
        raise RuntimeError("Simulated catalog failure.")

    monkeypatch.setattr(
        context.asset_catalog,
        "remove_record",
        fail_remove,
    )

    with pytest.raises(RuntimeError, match="Simulated catalog failure"):
        context.asset_service.remove(
            asset.id,
            delete_file=True,
        )

    assert managed_path.is_file()
    assert managed_path.read_text(encoding="utf-8") == "preserve this content"
    assert context.asset_catalog.get(asset.id).id == asset.id


def test_project_update_restores_manifest_when_registry_update_fails(
    settings,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    context = create_application_context(settings)

    project_path = tmp_path / "project-update-rollback"
    project = context.project_service.create(
        project_path,
        name="Original Project Name",
        description="Original description",
    )

    original_manifest = load_project_manifest(project_path)

    def fail_register(*_args, **_kwargs):
        raise RuntimeError("Simulated registry failure.")

    monkeypatch.setattr(
        context.project_store,
        "register",
        fail_register,
    )

    with pytest.raises(RuntimeError, match="Simulated registry failure"):
        context.project_service.update(
            project.project_id,
            name="Should Not Persist",
            description="Should not persist either.",
        )

    restored_manifest = load_project_manifest(project_path)

    assert restored_manifest.project.name == original_manifest.project.name
    assert restored_manifest.project.description == original_manifest.project.description

    registered = context.project_store.get(project.project_id)
    assert registered.name == "Original Project Name"


def test_competing_exports_publish_only_one_archive(
    settings,
    tmp_path: Path,
) -> None:
    context = create_application_context(settings)

    project_path = tmp_path / "export-race-project"
    project = context.project_service.create(
        project_path,
        name="Export Race Project",
    )

    source = tmp_path / "export-race.txt"
    source.write_text("concurrent export payload", encoding="utf-8")

    context.asset_service.import_file(
        project.project_id,
        source,
    )

    destination = tmp_path / "shared-export.zip"
    barrier = Barrier(2)

    def export() -> str:
        barrier.wait()

        try:
            context.project_transfer_service.export_project(
                project.project_id,
                destination,
            )
            return "exported"
        except FileExistsError:
            return "rejected"

    with ThreadPoolExecutor(max_workers=2) as executor:
        first = executor.submit(export)
        second = executor.submit(export)
        results = [first.result(), second.result()]

    assert results.count("exported") == 1
    assert results.count("rejected") == 1
    assert destination.is_file()

    import zipfile

    with zipfile.ZipFile(destination, "r") as archive:
        assert archive.testzip() is None

    temporary_files = list(tmp_path.glob(f".{destination.name}.*.tmp"))
    assert temporary_files == []
