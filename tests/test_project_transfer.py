"""Project transfer service tests."""

from __future__ import annotations

import hashlib
import stat
import zipfile
from pathlib import Path

import pytest

from worldengine.application import create_application_context
from worldengine.config import Settings
from worldengine.projects.manifest import load_project_manifest


def create_transfer_project(context, root: Path):
    """Create a project containing a blueprint and an imported asset."""

    project = context.project_service.create(
        root,
        name="Transfer Test Project",
        description="Portable project test.",
    )

    blueprint_root = root / "blueprints" / "worlds"
    blueprint_root.mkdir(parents=True)

    (blueprint_root / "example.yaml").write_text(
        "id: transfer-example\nname: Transfer Example\n",
        encoding="utf-8",
    )

    source = root.parent / "reference.txt"
    source.write_text(
        "Portable asset content.",
        encoding="utf-8",
    )

    asset = context.asset_service.import_file(
        project.project_id,
        source,
        name="Reference",
        tags=["portable", "test"],
    )

    return project, asset


def create_separate_context(
    settings,
    root: Path,
    *,
    external_storage_root: Path | None = None,
):
    """Create an application context with an independent engine workspace."""

    config = settings.config

    if external_storage_root is not None:
        config = config.model_copy(
            update={
                "storage": config.storage.model_copy(
                    update={"external_storage_root": external_storage_root.resolve()}
                )
            }
        )

    destination_settings = Settings(
        config=config,
        project_root=root.resolve(),
        config_path=settings.config_path,
    )

    return create_application_context(destination_settings)


def create_archive(context, project_id: str, archive_path: Path) -> Path:
    """Export one project and return its archive path."""

    return context.project_transfer_service.export_project(
        project_id,
        archive_path,
    )


def test_project_export_and_import_preserves_identity(
    settings,
    tmp_path: Path,
) -> None:
    source_context = create_application_context(settings)

    original_path = tmp_path / "original"
    archive_path = tmp_path / "project.wce.zip"
    imported_path = tmp_path / "imported"

    project, asset = create_transfer_project(
        source_context,
        original_path,
    )

    create_archive(source_context, project.project_id, archive_path)

    destination_context = create_separate_context(
        settings,
        tmp_path / "destination-engine",
    )

    imported = destination_context.project_transfer_service.import_project(
        archive_path,
        imported_path,
    )

    assert imported.project_id == project.project_id
    assert imported.name == project.name

    imported_manifest = load_project_manifest(imported_path)
    assert imported_manifest.project.id == project.project_id

    imported_assets = destination_context.asset_service.list(
        project.project_id,
    )

    assert len(imported_assets) == 1
    assert imported_assets[0].id == asset.id
    assert imported_assets[0].sha256 == asset.sha256
    assert imported_assets[0].tags == asset.tags
    assert imported_assets[0].available

    imported_asset_path = destination_context.project_storage.resolve_asset(
        imported_path,
        imported_manifest,
        imported_assets[0].relative_path,
    )

    assert hashlib.sha256(imported_asset_path.read_bytes()).hexdigest() == asset.sha256


def test_export_refuses_existing_archive(
    settings,
    tmp_path: Path,
) -> None:
    context = create_application_context(settings)

    project, _ = create_transfer_project(
        context,
        tmp_path / "original",
    )

    archive = tmp_path / "existing.zip"
    archive.write_text("preserve", encoding="utf-8")

    with pytest.raises(FileExistsError):
        context.project_transfer_service.export_project(
            project.project_id,
            archive,
        )

    assert archive.read_text(encoding="utf-8") == "preserve"


def test_import_refuses_existing_destination(
    settings,
    tmp_path: Path,
) -> None:
    context = create_application_context(settings)

    project, _ = create_transfer_project(
        context,
        tmp_path / "original",
    )

    archive = tmp_path / "project.zip"
    create_archive(context, project.project_id, archive)

    destination = tmp_path / "existing"
    destination.mkdir()

    marker = destination / "keep.txt"
    marker.write_text("preserve", encoding="utf-8")

    destination_context = create_separate_context(
        settings,
        tmp_path / "destination-engine",
    )

    with pytest.raises(FileExistsError):
        destination_context.project_transfer_service.import_project(
            archive,
            destination,
        )

    assert marker.read_text(encoding="utf-8") == "preserve"


def test_import_rejects_corrupted_archive(
    settings,
    tmp_path: Path,
) -> None:
    context = create_application_context(settings)

    project, _ = create_transfer_project(
        context,
        tmp_path / "original",
    )

    archive = tmp_path / "project.zip"
    create_archive(context, project.project_id, archive)

    corrupted = tmp_path / "corrupted.zip"

    with zipfile.ZipFile(archive, "r") as source:
        with zipfile.ZipFile(corrupted, "w") as target:
            for entry in source.infolist():
                data = source.read(entry.filename)

                if entry.filename.startswith("assets/"):
                    data = b"corrupted asset data"

                target.writestr(entry.filename, data)

    destination = tmp_path / "corrupted-import"
    destination_context = create_separate_context(
        settings,
        tmp_path / "destination-engine",
    )

    with pytest.raises(ValueError):
        destination_context.project_transfer_service.import_project(
            corrupted,
            destination,
        )

    assert not destination.exists()


def test_import_rejects_unsafe_archive_path(
    settings,
    tmp_path: Path,
) -> None:
    context = create_application_context(settings)

    project, _ = create_transfer_project(
        context,
        tmp_path / "original",
    )

    archive = tmp_path / "project.zip"
    create_archive(context, project.project_id, archive)

    malicious = tmp_path / "malicious.zip"

    with zipfile.ZipFile(archive, "r") as source:
        with zipfile.ZipFile(malicious, "w") as target:
            for entry in source.infolist():
                target.writestr(
                    entry.filename,
                    source.read(entry.filename),
                )

            target.writestr(
                "../outside.txt",
                "must not be extracted",
            )

    destination = tmp_path / "malicious-import"
    destination_context = create_separate_context(
        settings,
        tmp_path / "destination-engine",
    )

    with pytest.raises(ValueError, match="unsafe path"):
        destination_context.project_transfer_service.import_project(
            malicious,
            destination,
        )

    assert not destination.exists()
    assert not (tmp_path / "outside.txt").exists()


def test_export_detects_modified_asset(
    settings,
    tmp_path: Path,
) -> None:
    context = create_application_context(settings)

    project, asset = create_transfer_project(
        context,
        tmp_path / "original",
    )

    manifest = load_project_manifest(project.project_path)
    stored = context.project_storage.resolve_asset(
        project.project_path,
        manifest,
        asset.relative_path,
    )
    stored.write_text("modified", encoding="utf-8")

    with pytest.raises(ValueError, match="integrity"):
        context.project_transfer_service.export_project(
            project.project_id,
            tmp_path / "invalid.zip",
        )


def test_asset_catalog_import_preserves_asset_id(
    settings,
    tmp_path: Path,
) -> None:
    context = create_application_context(settings)

    project, asset = create_transfer_project(
        context,
        tmp_path / "original",
    )

    records = context.asset_catalog.export_project_records(
        project.project_id,
    )

    assert len(records) == 1
    assert records[0]["id"] == asset.id
    assert records[0]["project_id"] == project.project_id
    assert records[0]["sha256"] == asset.sha256
    assert records[0]["tags"] == asset.tags


def test_import_rejects_existing_project_id_without_changing_registration(
    settings,
    tmp_path: Path,
) -> None:
    source_context = create_application_context(settings)
    project, _ = create_transfer_project(
        source_context,
        tmp_path / "original",
    )

    archive = tmp_path / "project.zip"
    create_archive(source_context, project.project_id, archive)

    destination_context = create_separate_context(
        settings,
        tmp_path / "destination-engine",
    )

    existing_path = tmp_path / "already-registered"
    existing_path.mkdir()

    destination_context.project_store.register(
        load_project_manifest(project.project_path),
        existing_path,
    )

    destination = tmp_path / "imported"

    with pytest.raises(ValueError, match="already registered"):
        destination_context.project_transfer_service.import_project(
            archive,
            destination,
        )

    registered = destination_context.project_store.get(project.project_id)

    assert Path(registered.project_path) == existing_path.resolve()
    assert destination_context.project_store.list()
    assert not destination.exists()


def test_import_rejects_asset_id_collision_without_removing_existing_record(
    settings,
    tmp_path: Path,
) -> None:
    source_context = create_application_context(settings)
    project, asset = create_transfer_project(
        source_context,
        tmp_path / "original",
    )

    archive = tmp_path / "project.zip"
    create_archive(source_context, project.project_id, archive)

    records = source_context.asset_catalog.export_project_records(
        project.project_id,
    )

    destination_context = create_separate_context(
        settings,
        tmp_path / "destination-engine",
    )

    destination_context.asset_catalog.import_project_records(
        project.project_id,
        records,
    )

    destination = tmp_path / "imported"

    with pytest.raises(ValueError, match="Asset ID already exists"):
        destination_context.project_transfer_service.import_project(
            archive,
            destination,
        )

    existing = destination_context.asset_catalog.get(asset.id)

    assert existing.id == asset.id
    assert existing.sha256 == asset.sha256
    assert not destination.exists()

    with pytest.raises(KeyError):
        destination_context.project_store.get(project.project_id)


def test_external_storage_import_restores_files_and_metadata(
    settings,
    tmp_path: Path,
) -> None:
    source_context = create_application_context(settings)
    project, asset = create_transfer_project(
        source_context,
        tmp_path / "original",
    )

    archive = tmp_path / "project.zip"
    create_archive(source_context, project.project_id, archive)

    external_root = tmp_path / "external-storage"
    external_root.mkdir()

    destination_context = create_separate_context(
        settings,
        tmp_path / "destination-engine",
        external_storage_root=external_root,
    )

    destination = tmp_path / "imported"

    imported = destination_context.project_transfer_service.import_project(
        archive,
        destination,
        storage_mode="external",
    )

    manifest = load_project_manifest(destination)

    assert imported.project_id == project.project_id
    assert manifest.assets.storage_mode == "external"

    imported_assets = destination_context.asset_catalog.list(
        project_id=project.project_id,
    )

    assert len(imported_assets) == 1
    assert imported_assets[0].id == asset.id
    assert imported_assets[0].storage_mode == "external"
    assert imported_assets[0].available

    restored_path = destination_context.project_storage.resolve_asset(
        destination,
        manifest,
        imported_assets[0].relative_path,
    )

    assert restored_path.is_file()
    assert hashlib.sha256(restored_path.read_bytes()).hexdigest() == asset.sha256
    assert not (destination / "assets").exists()


def test_external_storage_import_requires_configured_root(
    settings,
    tmp_path: Path,
) -> None:
    source_context = create_application_context(settings)
    project, _ = create_transfer_project(
        source_context,
        tmp_path / "original",
    )

    archive = tmp_path / "project.zip"
    create_archive(source_context, project.project_id, archive)

    destination_context = create_separate_context(
        settings,
        tmp_path / "destination-engine",
    )

    destination = tmp_path / "imported"

    with pytest.raises(ValueError, match="configured external storage root"):
        destination_context.project_transfer_service.import_project(
            archive,
            destination,
            storage_mode="external",
        )

    assert not destination.exists()


def test_external_storage_import_refuses_existing_asset_root(
    settings,
    tmp_path: Path,
) -> None:
    source_context = create_application_context(settings)
    project, _ = create_transfer_project(
        source_context,
        tmp_path / "original",
    )

    archive = tmp_path / "project.zip"
    create_archive(source_context, project.project_id, archive)

    external_root = tmp_path / "external-storage"
    existing_asset_root = external_root / "projects" / project.project_id / "assets"
    existing_asset_root.mkdir(parents=True)

    marker = existing_asset_root / "keep.txt"
    marker.write_text("preserve", encoding="utf-8")

    destination_context = create_separate_context(
        settings,
        tmp_path / "destination-engine",
        external_storage_root=external_root,
    )

    destination = tmp_path / "imported"

    with pytest.raises(FileExistsError, match="External asset destination"):
        destination_context.project_transfer_service.import_project(
            archive,
            destination,
            storage_mode="external",
        )

    assert marker.read_text(encoding="utf-8") == "preserve"
    assert not destination.exists()


def test_external_import_rolls_back_files_and_registration_on_catalog_failure(
    settings,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    source_context = create_application_context(settings)
    project, _ = create_transfer_project(
        source_context,
        tmp_path / "original",
    )

    archive = tmp_path / "project.zip"
    create_archive(source_context, project.project_id, archive)

    external_root = tmp_path / "external-storage"
    external_root.mkdir()

    destination_context = create_separate_context(
        settings,
        tmp_path / "destination-engine",
        external_storage_root=external_root,
    )

    def fail_catalog_import(project_id, records):
        raise RuntimeError("Simulated catalog failure.")

    monkeypatch.setattr(
        destination_context.asset_catalog,
        "import_project_records",
        fail_catalog_import,
    )

    destination = tmp_path / "imported"

    with pytest.raises(RuntimeError, match="Simulated catalog failure"):
        destination_context.project_transfer_service.import_project(
            archive,
            destination,
            storage_mode="external",
        )

    assert not destination.exists()
    assert not (external_root / "projects" / project.project_id / "assets").exists()

    with pytest.raises(KeyError):
        destination_context.project_store.get(project.project_id)


def test_import_rejects_symbolic_link_archive_entry(
    settings,
    tmp_path: Path,
) -> None:
    source_context = create_application_context(settings)
    project, _ = create_transfer_project(
        source_context,
        tmp_path / "original",
    )

    archive = tmp_path / "project.zip"
    create_archive(source_context, project.project_id, archive)

    malicious = tmp_path / "symlink.zip"

    with zipfile.ZipFile(archive, "r") as source:
        with zipfile.ZipFile(malicious, "w") as target:
            for entry in source.infolist():
                target.writestr(
                    entry.filename,
                    source.read(entry.filename),
                )

            link = zipfile.ZipInfo("blueprints/link")
            link.create_system = 3
            link.external_attr = (stat.S_IFLNK | 0o777) << 16
            target.writestr(link, "outside-target")

    destination_context = create_separate_context(
        settings,
        tmp_path / "destination-engine",
    )

    destination = tmp_path / "imported"

    with pytest.raises(ValueError, match="symbolic link"):
        destination_context.project_transfer_service.import_project(
            malicious,
            destination,
        )

    assert not destination.exists()


def test_import_rejects_unreferenced_asset_file(
    settings,
    tmp_path: Path,
) -> None:
    source_context = create_application_context(settings)
    project, _ = create_transfer_project(
        source_context,
        tmp_path / "original",
    )

    archive = tmp_path / "project.zip"
    create_archive(source_context, project.project_id, archive)

    malicious = tmp_path / "unreferenced.zip"

    with zipfile.ZipFile(archive, "r") as source:
        with zipfile.ZipFile(malicious, "w") as target:
            for entry in source.infolist():
                target.writestr(
                    entry.filename,
                    source.read(entry.filename),
                )

            target.writestr(
                "assets/unreferenced.txt",
                "not listed in the asset catalog",
            )

    destination_context = create_separate_context(
        settings,
        tmp_path / "destination-engine",
    )

    destination = tmp_path / "imported"

    with pytest.raises(ValueError, match="unreferenced asset"):
        destination_context.project_transfer_service.import_project(
            malicious,
            destination,
        )

    assert not destination.exists()
