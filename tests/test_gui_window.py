"""Smoke tests for the WCE desktop application shell."""

from __future__ import annotations

from pathlib import Path

import pytest

pytest.importorskip("PySide6")

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication, QTableWidget

from worldengine.application import create_application_context
from worldengine.config import EngineConfig, Settings
from worldengine.gui.main_window import MainWindow
from worldengine.gui.pages.settings import SettingsPage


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


def test_main_window_initializes(main_window: MainWindow) -> None:
    assert main_window.windowTitle() == "World Construction Engine"
    assert main_window.minimumWidth() == 900
    assert main_window.minimumHeight() == 600
    assert main_window.accessibleName() == ("World Construction Engine desktop application")


def test_all_primary_navigation_pages_exist(
    main_window: MainWindow,
) -> None:
    expected = {
        "overview",
        "worlds",
        "blueprints",
        "assets",
        "construction",
        "settings",
        "transfer",
    }

    assert set(main_window.pages) == expected
    assert set(main_window.navigation_buttons) == expected
    assert set(main_window.navigation_shortcuts) == expected


def test_page_dictionary_order_matches_navigation_stack(
    main_window: MainWindow,
) -> None:
    expected_order = [page_id for page_id, _ in main_window.PAGE_DEFINITIONS]

    assert list(main_window.pages) == expected_order

    for index, page_id in enumerate(expected_order):
        assert main_window.page_stack.widget(index) is main_window.pages[page_id]


def test_overview_is_initial_page(main_window: MainWindow) -> None:
    assert main_window.page_stack.currentWidget() is main_window.pages["overview"]
    assert main_window.navigation_buttons["overview"].isChecked()


@pytest.mark.parametrize(
    "page_id",
    [
        "overview",
        "worlds",
        "blueprints",
        "assets",
        "construction",
        "settings",
        "transfer",
    ],
)
def test_navigation_selects_requested_page(
    main_window: MainWindow,
    page_id: str,
) -> None:
    main_window.navigate_to(page_id)

    expected_index = [item[0] for item in main_window.PAGE_DEFINITIONS].index(page_id)

    assert main_window.page_stack.currentIndex() == expected_index
    assert main_window.page_stack.currentWidget() is main_window.pages[page_id]
    assert main_window.navigation_buttons[page_id].isChecked()

    for other_id, button in main_window.navigation_buttons.items():
        assert button.isChecked() is (other_id == page_id)


def test_invalid_navigation_target_is_rejected(
    main_window: MainWindow,
) -> None:
    with pytest.raises(ValueError, match="Unknown application page"):
        main_window.navigate_to("unknown")


def test_navigation_shortcuts_are_registered(
    main_window: MainWindow,
) -> None:
    for index, (page_id, _) in enumerate(
        main_window.PAGE_DEFINITIONS,
        start=1,
    ):
        shortcut = main_window.navigation_shortcuts[page_id]

        assert shortcut.key().toString() == f"Ctrl+{index}"
        assert shortcut.context().name == "WindowShortcut"
        assert shortcut.context() == Qt.ShortcutContext.WindowShortcut


def test_navigation_shortcut_changes_page(
    main_window: MainWindow,
) -> None:
    main_window.navigation_shortcuts["transfer"].activated.emit()

    assert main_window.page_stack.currentWidget() is main_window.pages["transfer"]
    assert main_window.navigation_buttons["transfer"].isChecked()


def test_navigation_controls_have_accessible_names(
    main_window: MainWindow,
) -> None:
    for index, (page_id, title) in enumerate(
        main_window.PAGE_DEFINITIONS,
        start=1,
    ):
        button = main_window.navigation_buttons[page_id]

        assert button.accessibleName() == f"Navigate to {title}"
        assert f"Ctrl+{index}" in button.accessibleDescription()


def test_primary_pages_have_accessible_names(
    main_window: MainWindow,
) -> None:
    for page_id, title in main_window.PAGE_DEFINITIONS:
        page = main_window.pages[page_id]

        assert page.accessibleName() == title
        assert page.accessibleDescription()


def test_page_tables_have_accessible_names(
    main_window: MainWindow,
) -> None:
    expected = {
        "worlds": "Registered projects",
        "assets": "Project assets",
        "construction": "Construction tasks",
    }

    for page_id, accessible_name in expected.items():
        table = main_window.pages[page_id].findChild(QTableWidget)

        assert table is not None
        assert table.accessibleName() == accessible_name
        assert table.accessibleDescription()
        assert not table.tabKeyNavigation()


def test_settings_is_a_real_page(
    main_window: MainWindow,
) -> None:
    assert isinstance(main_window.pages["settings"], SettingsPage)


def test_context_is_shared_with_overview(
    main_window: MainWindow,
) -> None:
    overview = main_window.pages["overview"]

    assert overview.context is main_window.context


def test_context_remains_lazily_initialized(
    main_window: MainWindow,
) -> None:
    context = main_window.context

    assert context._task_store is None
    assert context._project_store is None
    assert context._asset_catalog is None


def test_worlds_and_blueprints_are_real_workflow_pages(
    main_window: MainWindow,
) -> None:
    from worldengine.gui.pages.blueprints import BlueprintsPage
    from worldengine.gui.pages.worlds import WorldsPage

    assert isinstance(main_window.pages["worlds"], WorldsPage)
    assert isinstance(main_window.pages["blueprints"], BlueprintsPage)


def test_project_selection_is_shared(
    main_window: MainWindow,
) -> None:
    worlds = main_window.pages["worlds"]
    blueprints = main_window.pages["blueprints"]
    assets = main_window.pages["assets"]
    construction = main_window.pages["construction"]
    transfer = main_window.pages["transfer"]

    assert worlds.selection is main_window.project_selection
    assert blueprints.selection is main_window.project_selection
    assert assets.selection is main_window.project_selection
    assert construction.selection is main_window.project_selection
    assert transfer.selection is main_window.project_selection
