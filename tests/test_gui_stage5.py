"""Integration tests for Stage 5 desktop workflows."""

from __future__ import annotations

from pathlib import Path

import pytest

pytest.importorskip("PySide6")

from PySide6.QtWidgets import QApplication

from worldengine.application import create_application_context
from worldengine.config import EngineConfig, Settings
from worldengine.gui.main_window import MainWindow
from worldengine.gui.pages.assets import AssetLibraryPage
from worldengine.gui.pages.construction import ConstructionPage
from worldengine.gui.pages.transfer import ProjectTransferPage
from worldengine.gui.state import ProjectSelection


@pytest.fixture(scope="session")
def qt_application() -> QApplication:
    application = QApplication.instance()
    if application is None:
        application = QApplication([])
    return application


@pytest.fixture
def window(tmp_path: Path, qt_application: QApplication):
    settings = Settings(
        config=EngineConfig(),
        project_root=tmp_path,
        config_path=None,
    )
    context = create_application_context(settings)
    result = MainWindow(context)

    yield result

    result.close()
    result.deleteLater()


def create_project(window: MainWindow, path: Path):
    project = window.context.project_service.create(
        path,
        name=path.name,
    )
    window.project_selection.select(window.pages["worlds"].projects.get(project.project_id))
    return project


def write_blueprint(path: Path, *, name: str = "Stage 5 World") -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        f"""
schema_version: "1.0"
id: stage-five-world
name: {name}
description: Stage 5 GUI integration test
units: metric
regions:
  - id: central-region
    name: Central Region
    biome: temperate
    description: Test region
    elevation_min_m: 100
    elevation_max_m: 500
rules:
  gravity_m_s2: 9.81
metadata: {{}}
""".strip(),
        encoding="utf-8",
    )
    return path


def test_stage5_pages_share_project_selection(window: MainWindow) -> None:
    assert isinstance(window.pages["assets"], AssetLibraryPage)
    assert isinstance(window.pages["construction"], ConstructionPage)
    assert isinstance(window.pages["transfer"], ProjectTransferPage)

    for page_id in ("assets", "construction", "transfer"):
        assert window.pages[page_id].selection is window.project_selection


def test_stage5_pages_do_not_initialize_database_at_startup(
    window: MainWindow,
) -> None:
    context = window.context

    assert context._project_store is None
    assert context._asset_catalog is None
    assert context._task_store is None
    assert context._artifact_store is None
    assert context._construction_manager is None


def test_asset_import_verify_edit_and_remove(
    window: MainWindow,
    tmp_path: Path,
) -> None:
    project = create_project(window, tmp_path / "Asset World")
    source = tmp_path / "terrain.txt"
    source.write_text("terrain data", encoding="utf-8")

    page = window.pages["assets"]
    asset = page.import_file(
        source,
        name="Terrain Data",
        description="Imported test asset",
        category="terrain",
        tags=["map", "test"],
        metadata={"source": "pytest"},
    )

    assert asset.project_id == project.project_id
    assert asset.name == "Terrain Data"
    assert asset.available
    assert page.table.rowCount() == 1

    verification = page.adapter.verify(asset.id)
    assert verification.available
    assert verification.valid

    updated = page.adapter.update_metadata(
        asset.id,
        name="Updated Terrain",
        description="Updated description",
        category="terrain",
        tags=["updated"],
        metadata={"revision": 2},
    )
    assert updated.name == "Updated Terrain"
    assert updated.tags == ("updated",)

    page.adapter.remove(asset.id, delete_file=False)
    assert page.adapter.list(project.project_id).asset_count == 0


def test_asset_verification_detects_modified_file(
    window: MainWindow,
    tmp_path: Path,
) -> None:
    create_project(window, tmp_path / "Integrity World")
    source = tmp_path / "asset.bin"
    source.write_bytes(b"original")

    page = window.pages["assets"]
    asset = page.import_file(
        source,
        name="Integrity Test",
        category="test",
    )

    project = window.context.project_service.get(asset.project_id)
    manifest = window.context.project_service.inspect(asset.project_id)["manifest"]

    from worldengine.projects.models import ProjectManifest

    parsed_manifest = ProjectManifest.model_validate(manifest)
    stored = window.context.project_storage.resolve_asset(
        project.project_path,
        parsed_manifest,
        asset.relative_path,
    )
    stored.write_bytes(b"modified")

    verification = page.adapter.verify(asset.id)
    assert verification.available
    assert not verification.valid


def test_construction_import_and_task_status_update(
    window: MainWindow,
    tmp_path: Path,
) -> None:
    project = create_project(window, tmp_path / "Construction World")
    blueprint = write_blueprint(Path(project.project_path) / "blueprints" / "world.yaml")

    page = window.pages["construction"]
    page.refresh()

    assert page.blueprint_combo.count() == 1

    result = page.construction.import_blueprint(
        blueprint,
        project_id=project.project_id,
    )

    assert result.task_count > 0
    page.plan_id_input.setText(result.plan_id)
    page.inspect_plan(result.plan_id)

    assert page.task_table.rowCount() == result.task_count

    first_task_id = result.task_ids[next(iter(result.task_ids))]
    updated = window.context.task_service.set_status(
        first_task_id,
        "running",
    )
    assert updated.status == "running"

    page.inspect_plan(result.plan_id)
    assert page.task_table.rowCount() == result.task_count


def test_construction_reconciliation_uses_existing_service(
    window: MainWindow,
    tmp_path: Path,
) -> None:
    project = create_project(window, tmp_path / "Reconciliation World")
    blueprint_dir = Path(project.project_path) / "blueprints"

    old_path = write_blueprint(
        blueprint_dir / "old.yaml",
        name="Original World",
    )
    new_path = write_blueprint(
        blueprint_dir / "new.yaml",
        name="Revised World",
    )

    page = window.pages["construction"]
    page.refresh()

    result = page.construction.reconcile_blueprints(
        old_path,
        new_path,
        project_id=project.project_id,
    )

    assert result.reconciliation.old_plan_id
    assert result.reconciliation.new_plan_id
    assert result.reconciliation.task_count > 0


def test_project_transfer_round_trip(
    window: MainWindow,
    tmp_path: Path,
) -> None:
    project = create_project(window, tmp_path / "Transfer Source")
    source = tmp_path / "transfer-asset.txt"
    source.write_text("portable asset", encoding="utf-8")

    window.pages["assets"].import_file(
        source,
        name="Portable Asset",
        category="documents",
    )

    export_page = window.pages["transfer"]
    archive = tmp_path / "portable-project.zip"

    exported = export_page.export_to(archive)
    assert exported.archive_path.is_file()

    # Import into an independent engine workspace. Project identity is
    # intentionally preserved, so importing into the source registry
    # would correctly trigger duplicate-ID protection.
    destination_settings = Settings(
        config=window.context.settings.config,
        project_root=tmp_path / "destination-engine",
        config_path=window.context.settings.config_path,
    )
    destination_context = create_application_context(destination_settings)
    destination_selection = ProjectSelection()

    import_page = ProjectTransferPage(
        destination_context,
        destination_selection,
    )

    imported_path = tmp_path / "Imported Transfer Project"
    imported = import_page.import_from(
        archive,
        imported_path,
        storage_mode="project",
    )

    assert imported.project.project_id == project.project_id
    assert imported.project.project_path == str(imported_path.resolve())
    assert destination_selection.project_id == project.project_id

    assets = destination_context.asset_service.list(project.project_id)
    assert len(assets) == 1
    assert assets[0].available
    assert assets[0].name == "Portable Asset"


def test_project_transfer_rejects_existing_destination(
    window: MainWindow,
    tmp_path: Path,
) -> None:
    project = create_project(window, tmp_path / "Existing Destination Source")
    archive = tmp_path / "source.zip"
    window.pages["transfer"].export_to(archive)

    destination = tmp_path / "already-exists"
    destination.mkdir()

    with pytest.raises(FileExistsError):
        window.pages["transfer"].import_from(
            archive,
            destination,
            storage_mode="project",
        )

    assert destination.is_dir()
    assert window.context.project_service.get(project.project_id).available


def test_asset_refresh_failure_clears_stale_selection(
    window: MainWindow,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from PySide6.QtWidgets import QMessageBox

    create_project(window, tmp_path / "Asset Refresh World")
    source = tmp_path / "terrain.txt"
    source.write_text("terrain data", encoding="utf-8")

    page = window.pages["assets"]
    page.import_file(
        source,
        name="Terrain",
        category="terrain",
    )

    assert page.table.rowCount() == 1

    # Asset actions require an explicitly selected row.
    page.table.setCurrentCell(0, 0)
    page.table.selectRow(0)

    assert page.edit_button.isEnabled()

    def fail_list(*args, **kwargs):
        raise RuntimeError("Simulated asset catalog failure")

    monkeypatch.setattr(page.adapter, "list", fail_list)
    monkeypatch.setattr(QMessageBox, "critical", lambda *args: None)

    page.refresh()

    assert page.table.rowCount() == 0
    assert not page.edit_button.isEnabled()
    assert not page.verify_button.isEnabled()
    assert not page.remove_button.isEnabled()
    assert "Simulated asset catalog failure" in page.details.toPlainText()


def test_construction_project_switch_clears_previous_project_data(
    window: MainWindow,
    tmp_path: Path,
) -> None:
    first_project = create_project(
        window,
        tmp_path / "First Construction World",
    )
    blueprint = write_blueprint(
        Path(first_project.project_path) / "blueprints" / "world.yaml",
    )

    page = window.pages["construction"]
    page.refresh()

    result = page.construction.import_blueprint(
        blueprint,
        project_id=first_project.project_id,
    )
    page.plan_id_input.setText(result.plan_id)
    page.inspect_plan(result.plan_id)

    assert page.task_table.rowCount() > 0
    assert page.plan_id_input.text() == result.plan_id

    create_project(window, tmp_path / "Second Construction World")

    assert page.blueprint_combo.count() == 0
    assert page.old_blueprint_combo.count() == 0
    assert page.new_blueprint_combo.count() == 0
    assert page.plan_id_input.text() == ""
    assert page.task_table.rowCount() == 0
    assert not page.update_status_button.isEnabled()
    assert not page.inspect_button.isEnabled()


def test_failed_plan_inspection_clears_previous_task_rows(
    window: MainWindow,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from PySide6.QtWidgets import QMessageBox

    project = create_project(
        window,
        tmp_path / "Failed Plan Inspection World",
    )
    blueprint = write_blueprint(
        Path(project.project_path) / "blueprints" / "world.yaml",
    )

    page = window.pages["construction"]
    result = page.construction.import_blueprint(
        blueprint,
        project_id=project.project_id,
    )
    page.plan_id_input.setText(result.plan_id)
    page.inspect_plan(result.plan_id)

    assert page.task_table.rowCount() > 0

    def fail_inspection(plan_id: str):
        raise RuntimeError("Simulated plan inspection failure")

    monkeypatch.setattr(
        page.construction,
        "inspect_plan",
        fail_inspection,
    )
    monkeypatch.setattr(QMessageBox, "critical", lambda *args: None)

    page.inspect_plan("invalid-plan-id")

    assert page.task_table.rowCount() == 0
    assert not page.update_status_button.isEnabled()
    assert "Simulated plan inspection failure" in page.output.toPlainText()


def test_inspect_plan_button_tracks_plan_id_input(
    window: MainWindow,
    tmp_path: Path,
) -> None:
    create_project(window, tmp_path / "Plan Button World")

    page = window.pages["construction"]

    assert not page.inspect_button.isEnabled()

    page.plan_id_input.setText("example-plan-id")
    assert page.inspect_button.isEnabled()

    page.plan_id_input.clear()
    assert not page.inspect_button.isEnabled()
