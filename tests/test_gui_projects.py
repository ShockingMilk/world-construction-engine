"""Tests for desktop project and blueprint workflows."""

from __future__ import annotations

from pathlib import Path

import pytest

pytest.importorskip("PySide6")

from PySide6.QtWidgets import QApplication, QMessageBox

from worldengine.application import create_application_context
from worldengine.config import EngineConfig, Settings, StorageConfig
from worldengine.gui.main_window import MainWindow
from worldengine.gui.pages.blueprints import BlueprintsPage
from worldengine.gui.pages.worlds import ProjectDialog, WorldsPage


@pytest.fixture(scope="session")
def qt_application() -> QApplication:
    application = QApplication.instance()
    if application is None:
        application = QApplication([])
    return application


@pytest.fixture
def window(tmp_path, qt_application: QApplication) -> MainWindow:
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


def test_worlds_page_is_connected_to_shared_context(window: MainWindow) -> None:
    page = window.pages["worlds"]

    assert isinstance(page, WorldsPage)
    assert page.context is window.context
    assert page.selection is window.project_selection


def test_blueprints_page_uses_same_project_selection(window: MainWindow) -> None:
    page = window.pages["blueprints"]

    assert isinstance(page, BlueprintsPage)
    assert page.context is window.context
    assert page.selection is window.project_selection


def test_startup_does_not_initialize_project_database(window: MainWindow) -> None:
    context = window.context

    assert context._project_store is None
    assert context._task_store is None
    assert context._asset_catalog is None


def test_refresh_loads_empty_project_list(window: MainWindow) -> None:
    page = window.pages["worlds"]
    page.refresh()

    assert page.table.rowCount() == 0
    assert window.context._project_store is not None


def test_project_create_and_blueprint_directory_discovery(
    window: MainWindow,
    tmp_path,
) -> None:
    worlds = window.pages["worlds"]
    worlds.refresh()

    project_path = tmp_path / "Example World"
    project = worlds.projects.create(
        project_path,
        name="Example World",
        description="GUI integration test",
    )

    window.project_selection.select(project)

    blueprint_directory = project_path / "blueprints"
    assert blueprint_directory.is_dir()

    blueprint_path = blueprint_directory / "example.yaml"
    blueprint_path.write_text(
        """
schema_version: "1.0"
id: example-world
name: Example World
description: GUI integration test
units: metric
regions:
  - id: central-region
    name: Central Region
    biome: temperate
""".strip(),
        encoding="utf-8",
    )

    blueprints = window.pages["blueprints"]
    blueprints.refresh()

    assert blueprints.blueprint_combo.count() == 1
    assert blueprints.blueprint_combo.currentText() == "example.yaml"


def test_blueprint_validation_and_plan_preview_are_read_only(
    window: MainWindow,
    tmp_path,
) -> None:
    worlds = window.pages["worlds"]
    worlds.refresh()

    project_path = tmp_path / "Preview World"
    project = worlds.projects.create(
        project_path,
        name="Preview World",
    )
    window.project_selection.select(project)

    blueprint_directory = project_path / "blueprints"
    assert blueprint_directory.is_dir()

    blueprint_path = blueprint_directory / "preview.yaml"
    blueprint_path.write_text(
        """
schema_version: "1.0"
id: preview-world
name: Preview World
regions: []
""".strip(),
        encoding="utf-8",
    )

    blueprints = window.pages["blueprints"]
    blueprints.refresh()

    blueprints.validate_selected()
    assert "validation successful" in blueprints.output.toPlainText().lower()

    blueprints.preview_selected()
    output = blueprints.output.toPlainText()

    assert "Construction Plan Preview" in output
    assert "Preview only" in output
    assert window.context._task_store is None


def test_invalid_blueprint_is_reported_without_crashing(
    window: MainWindow,
    tmp_path,
    monkeypatch,
) -> None:
    monkeypatch.setattr(QMessageBox, "warning", lambda *args: None)
    worlds = window.pages["worlds"]
    worlds.refresh()

    project_path = tmp_path / "Invalid World"
    project = worlds.projects.create(
        project_path,
        name="Invalid World",
    )
    window.project_selection.select(project)

    blueprint_directory = project_path / "blueprints"
    assert blueprint_directory.is_dir()

    (blueprint_directory / "invalid.yaml").write_text(
        "not_a_valid_blueprint: true\n",
        encoding="utf-8",
    )

    blueprints = window.pages["blueprints"]
    blueprints.refresh()
    blueprints._validate_path(blueprint_directory / "invalid.yaml")

    assert "validation failed" in blueprints.output.toPlainText().lower()


def test_project_creation_dialog_explains_required_fields(
    window: MainWindow,
) -> None:
    dialog = ProjectDialog(settings=window.context.settings)

    assert "Required fields" in dialog.required_information.text()
    assert "Project name" in dialog.name_input.placeholderText() or (
        dialog.name_input.placeholderText() == "Enter a project name"
    )
    assert dialog.storage_mode.currentData() == "project"


def test_external_storage_option_is_disabled_without_configuration(
    window: MainWindow,
) -> None:
    dialog = ProjectDialog(settings=window.context.settings)

    external_item = dialog.storage_mode.model().item(1)

    assert external_item is not None
    assert not external_item.isEnabled()


def test_project_creation_creates_standard_directories(
    window: MainWindow,
    tmp_path,
) -> None:
    project_path = tmp_path / "Standard World"

    window.context.project_service.create(
        project_path,
        name="Standard World",
    )

    assert project_path.is_dir()
    assert (project_path / "wce-project.yaml").is_file()
    assert (project_path / "blueprints").is_dir()
    assert (project_path / "assets").is_dir()


def test_external_project_creation_requires_configured_storage(
    window: MainWindow,
    tmp_path,
) -> None:
    project_path = tmp_path / "External World"

    with pytest.raises(ValueError, match="no external storage root is configured"):
        window.context.project_service.create(
            project_path,
            name="External World",
            storage_mode="external",
        )

    assert not project_path.exists()


def test_external_project_creation_uses_configured_storage(
    tmp_path,
    qt_application: QApplication,
) -> None:
    external_root = tmp_path / "external-storage"
    external_root.mkdir()

    settings = Settings(
        config=EngineConfig(
            storage=StorageConfig(
                external_storage_root=external_root,
            )
        ),
        project_root=tmp_path,
        config_path=None,
    )

    context = create_application_context(settings)
    project_path = tmp_path / "External World"

    project = context.project_service.create(
        project_path,
        name="External World",
        storage_mode="external",
    )

    inspection = context.project_service.inspect(project.project_id)

    assert inspection["valid"]
    assert inspection["blueprint_valid"]
    assert inspection["asset_storage_valid"]
    assert (project_path / "blueprints").is_dir()
    assert inspection["asset_directory"] is not None
    assert Path(inspection["asset_directory"]).is_dir()


def test_blueprint_discovery_survives_unavailable_external_storage(
    tmp_path,
    qt_application: QApplication,
) -> None:
    external_root = tmp_path / "external-storage"
    external_root.mkdir()

    settings = Settings(
        config=EngineConfig(
            storage=StorageConfig(
                external_storage_root=external_root,
            )
        ),
        project_root=tmp_path,
        config_path=None,
    )

    context = create_application_context(settings)
    window = MainWindow(context)

    try:
        project_path = tmp_path / "External Blueprint World"

        project = context.project_service.create(
            project_path,
            name="External Blueprint World",
            storage_mode="external",
        )

        blueprint_path = project_path / "blueprints" / "world.yaml"
        blueprint_path.write_text(
            """
schema_version: "1.0"
id: external-blueprint-world
name: External Blueprint World
description: Blueprint discovery with unavailable external storage.
units: metric
regions: []
""".strip(),
            encoding="utf-8",
        )

        # Simulate the external drive becoming unavailable after creation.
        unavailable_root = tmp_path / "external-storage-offline"
        external_root.rename(unavailable_root)

        window.project_selection.select(window.pages["worlds"].projects.get(project.project_id))

        blueprints = window.pages["blueprints"]
        blueprints.refresh()

        assert blueprints.blueprint_combo.count() == 1
        assert blueprints.blueprint_combo.currentText() == "world.yaml"

        output = blueprints.output.toPlainText().lower()

        assert "asset storage warning" in output
        assert "external storage is unavailable" in output
    finally:
        window.close()
        window.deleteLater()


def test_blueprint_refresh_failure_clears_stale_selection(
    window: MainWindow,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from PySide6.QtWidgets import QMessageBox

    project_path = tmp_path / "Blueprint Refresh World"
    project = window.context.project_service.create(
        project_path,
        name="Blueprint Refresh World",
    )

    blueprint_path = project_path / "blueprints" / "world.yaml"
    blueprint_path.write_text(
        """
schema_version: "1.0"
id: blueprint-refresh-world
name: Blueprint Refresh World
description: Refresh failure regression test.
units: metric
regions: []
""".strip(),
        encoding="utf-8",
    )

    window.project_selection.select(project)

    page = window.pages["blueprints"]
    page.refresh()

    assert page.blueprint_combo.count() == 1
    assert page.validate_button.isEnabled()

    def fail_inspection(project_id: str):
        raise RuntimeError("Simulated project inspection failure")

    monkeypatch.setattr(
        window.context.project_service,
        "inspect",
        fail_inspection,
    )
    monkeypatch.setattr(QMessageBox, "critical", lambda *args: None)

    page.refresh()

    assert page.blueprint_combo.count() == 0
    assert not page.validate_button.isEnabled()
    assert not page.preview_button.isEnabled()
    assert "Simulated project inspection failure" in page.output.toPlainText()
