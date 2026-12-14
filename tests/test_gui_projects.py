"""Tests for desktop project and blueprint workflows."""

from __future__ import annotations

import pytest

pytest.importorskip("PySide6")

from PySide6.QtWidgets import QApplication, QMessageBox

from worldengine.application import create_application_context
from worldengine.config import EngineConfig, Settings
from worldengine.gui.main_window import MainWindow
from worldengine.gui.pages.blueprints import BlueprintsPage
from worldengine.gui.pages.worlds import WorldsPage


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
    blueprint_directory.mkdir()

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
    blueprint_directory.mkdir()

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
    blueprint_directory.mkdir()

    (blueprint_directory / "invalid.yaml").write_text(
        "not_a_valid_blueprint: true\n",
        encoding="utf-8",
    )

    blueprints = window.pages["blueprints"]
    blueprints.refresh()
    blueprints._validate_path(blueprint_directory / "invalid.yaml")

    assert "validation failed" in blueprints.output.toPlainText().lower()
