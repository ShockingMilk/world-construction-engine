"""Tests for the read-only desktop Settings page."""

from __future__ import annotations

from pathlib import Path

import pytest

pytest.importorskip("PySide6")

from PySide6.QtWidgets import QApplication

from worldengine.application import create_application_context
from worldengine.config import EngineConfig, Settings, StorageConfig
from worldengine.gui.pages.settings import SettingsPage


@pytest.fixture(scope="session")
def qt_application() -> QApplication:
    application = QApplication.instance()

    if application is None:
        application = QApplication([])

    return application


def create_page(
    tmp_path: Path,
    qt_application: QApplication,
    *,
    config: EngineConfig | None = None,
    config_path: Path | None = None,
) -> tuple[SettingsPage, object]:
    settings = Settings(
        config=config or EngineConfig(),
        project_root=tmp_path,
        config_path=config_path,
    )
    context = create_application_context(settings)

    return SettingsPage(context), context


def test_settings_page_displays_application_configuration(
    tmp_path: Path,
    qt_application: QApplication,
) -> None:
    config_path = tmp_path / "engine.yaml"
    config_path.write_text(
        "application:\n  name: Test Engine\n  log_level: DEBUG\n",
        encoding="utf-8",
    )

    page, _ = create_page(
        tmp_path,
        qt_application,
        config=EngineConfig(
            application={
                "name": "Test Engine",
                "log_level": "DEBUG",
            }
        ),
        config_path=config_path,
    )

    assert page._value_labels["application_name"].text() == "Test Engine"
    assert page._value_labels["log_level"].text() == "DEBUG"
    assert page._value_labels["configuration_file"].text() == str(config_path)


def test_settings_page_displays_resolved_storage_locations(
    tmp_path: Path,
    qt_application: QApplication,
) -> None:
    page, context = create_page(tmp_path, qt_application)

    assert page._value_labels["workspace_root"].text() == str(context.storage_layout.workspace_root)
    assert page._value_labels["state_database"].text() == str(context.database_path)
    assert page._value_labels["data_root"].text() == str(context.storage_layout.data_root)
    assert page._value_labels["storage_mode"].text() == ("Workspace-managed storage")


def test_settings_page_reports_unconfigured_external_storage(
    tmp_path: Path,
    qt_application: QApplication,
) -> None:
    page, _ = create_page(tmp_path, qt_application)

    assert page._value_labels["external_storage_root"].text() == "Not configured"
    assert page._value_labels["external_storage_status"].text().startswith("Not configured")


def test_settings_page_reports_available_external_storage(
    tmp_path: Path,
    qt_application: QApplication,
) -> None:
    external_root = tmp_path / "external-storage"
    external_root.mkdir()

    config = EngineConfig(storage=StorageConfig(external_storage_root=external_root))
    page, _ = create_page(
        tmp_path,
        qt_application,
        config=config,
    )

    assert page._value_labels["storage_mode"].text() == ("External managed storage")
    assert page._value_labels["external_storage_root"].text() == str(external_root.resolve())
    assert page._value_labels["external_storage_status"].text() == "Present"


def test_settings_page_reports_missing_external_storage(
    tmp_path: Path,
    qt_application: QApplication,
) -> None:
    external_root = tmp_path / "missing-storage"

    config = EngineConfig(storage=StorageConfig(external_storage_root=external_root))
    page, _ = create_page(
        tmp_path,
        qt_application,
        config=config,
    )

    assert page._value_labels["external_storage_status"].text() == ("Not created yet")


def test_settings_page_refreshes_path_status(
    tmp_path: Path,
    qt_application: QApplication,
) -> None:
    page, context = create_page(tmp_path, qt_application)
    workspace = context.storage_layout.workspace_root

    assert page._value_labels["workspace_status"].text() == "Not created yet"

    workspace.mkdir(parents=True)
    page.refresh()

    assert page._value_labels["workspace_status"].text() == "Present"


def test_settings_page_does_not_initialize_persistence_or_create_directories(
    tmp_path: Path,
    qt_application: QApplication,
) -> None:
    page, context = create_page(tmp_path, qt_application)

    page.refresh()

    assert context._task_store is None
    assert context._project_store is None
    assert context._asset_catalog is None
    assert not context.storage_layout.workspace_root.exists()


def test_settings_page_has_accessible_controls(
    tmp_path: Path,
    qt_application: QApplication,
) -> None:
    page, _ = create_page(tmp_path, qt_application)

    assert page.accessibleName() == "Settings"
    assert page.accessibleDescription()
    assert page.refresh_button.accessibleName() == "Refresh Status"

    for label in page._value_labels.values():
        assert label.accessibleName()
        assert label.accessibleDescription()
