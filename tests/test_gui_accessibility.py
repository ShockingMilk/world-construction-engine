"""Tests for shared desktop accessibility configuration."""

from __future__ import annotations

from pathlib import Path

import pytest

pytest.importorskip("PySide6")

from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QLineEdit,
    QPlainTextEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from worldengine.application import create_application_context
from worldengine.config import EngineConfig, Settings
from worldengine.gui.accessibility import configure_page_accessibility
from worldengine.gui.main_window import MainWindow


@pytest.fixture(scope="session")
def qt_application() -> QApplication:
    application = QApplication.instance()

    if application is None:
        application = QApplication([])

    return application


@pytest.fixture
def main_window(
    tmp_path: Path,
    qt_application: QApplication,
) -> MainWindow:
    settings = Settings(
        config=EngineConfig(),
        project_root=tmp_path,
        config_path=None,
    )

    context = create_application_context(settings)
    window = MainWindow(context)

    yield window

    window.close()
    window.deleteLater()


def test_accessibility_helper_assigns_meaningful_control_metadata(
    qt_application: QApplication,
) -> None:
    page = QWidget()
    layout = QVBoxLayout(page)

    button = QPushButton("&Refresh")
    field = QLineEdit()
    field.setPlaceholderText("Search project assets")

    combo = QComboBox()
    combo.setObjectName("asset_category_filter")
    combo.addItem("All categories")

    editor = QPlainTextEdit()
    editor.setReadOnly(True)
    editor.setPlaceholderText("Asset verification results")

    layout.addWidget(button)
    layout.addWidget(field)
    layout.addWidget(combo)
    layout.addWidget(editor)

    configure_page_accessibility(
        page,
        page_name="Accessibility test page",
        description="Tests accessible control metadata.",
    )

    assert page.accessibleName() == "Accessibility test page"

    assert button.accessibleName() == "Refresh"
    assert button.accessibleDescription()

    assert field.accessibleName() == "Search project assets"
    assert "search project assets" in field.accessibleDescription().lower()

    assert combo.accessibleName() == "Asset category filter"
    assert "asset category filter" in combo.accessibleDescription().lower()

    assert editor.accessibleName() == "Asset verification results"
    assert "read-only" in editor.accessibleDescription().lower()

    page.deleteLater()


def test_explicit_accessible_metadata_is_preserved(
    qt_application: QApplication,
) -> None:
    page = QWidget()
    layout = QVBoxLayout(page)

    button = QPushButton("Run")
    button.setAccessibleName("Run validation")
    button.setAccessibleDescription("Validate the selected blueprint.")

    field = QLineEdit()
    field.setPlaceholderText("Search")
    field.setAccessibleName("Blueprint search")
    field.setAccessibleDescription("Search blueprint names and descriptions.")

    layout.addWidget(button)
    layout.addWidget(field)

    configure_page_accessibility(
        page,
        page_name="Blueprints",
        description="Blueprint validation and discovery.",
    )

    assert button.accessibleName() == "Run validation"
    assert button.accessibleDescription() == ("Validate the selected blueprint.")

    assert field.accessibleName() == "Blueprint search"
    assert field.accessibleDescription() == ("Search blueprint names and descriptions.")

    page.deleteLater()


def test_all_primary_page_controls_have_accessible_names_and_descriptions(
    main_window: MainWindow,
) -> None:
    from PySide6.QtWidgets import (
        QAbstractButton,
        QComboBox,
        QLineEdit,
        QPlainTextEdit,
        QTableWidget,
    )

    for page_id, page in main_window.pages.items():
        for widget in page.findChildren(QAbstractButton):
            # Qt creates internal table-view controls, including the
            # corner button. These are implementation details rather
            # than application controls.
            if widget.objectName().startswith("qt_"):
                continue

            assert widget.accessibleName(), (
                f"{page_id}: button {widget.text()!r} "
                f"({widget.objectName()!r}) has no accessible name"
            )
            assert widget.accessibleDescription(), (
                f"{page_id}: button {widget.text()!r} ({widget.objectName()!r}) has no description"
            )

        for widget in page.findChildren(QLineEdit):
            assert widget.accessibleName(), (
                f"{page_id}: line edit {widget.objectName()!r} has no accessible name"
            )
            assert widget.accessibleDescription(), (
                f"{page_id}: line edit {widget.objectName()!r} has no accessible description"
            )

        for widget in page.findChildren(QComboBox):
            assert widget.accessibleName(), (
                f"{page_id}: combo box {widget.objectName()!r} has no accessible name"
            )
            assert widget.accessibleDescription(), (
                f"{page_id}: combo box {widget.objectName()!r} has no accessible description"
            )

        for widget in page.findChildren(QPlainTextEdit):
            assert widget.accessibleName(), (
                f"{page_id}: text editor {widget.objectName()!r} has no accessible name"
            )
            assert widget.accessibleDescription(), (
                f"{page_id}: text editor {widget.objectName()!r} has no accessible description"
            )

        for widget in page.findChildren(QTableWidget):
            assert widget.accessibleName(), f"{page_id}: table has no accessible name"
            assert widget.accessibleDescription(), f"{page_id}: table has no accessible description"
