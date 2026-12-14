"""Smoke tests for the WCE desktop application shell."""

from __future__ import annotations

import pytest

pytest.importorskip("PySide6")

from PySide6.QtWidgets import QApplication

from worldengine.application import create_application_context
from worldengine.config import EngineConfig, Settings
from worldengine.gui.main_window import MainWindow


@pytest.fixture(scope="session")
def qt_application() -> QApplication:
    application = QApplication.instance()

    if application is None:
        application = QApplication([])

    return application


@pytest.fixture
def main_window(
    tmp_path,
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


def test_overview_is_initial_page(main_window: MainWindow) -> None:
    assert main_window.page_stack.currentIndex() == 0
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
    ],
)
def test_navigation_selects_requested_page(
    main_window: MainWindow,
    page_id: str,
) -> None:
    main_window.navigate_to(page_id)

    expected_index = list(main_window.pages).index(page_id)

    assert main_window.page_stack.currentIndex() == expected_index
    assert main_window.navigation_buttons[page_id].isChecked()

    for other_id, button in main_window.navigation_buttons.items():
        assert button.isChecked() is (other_id == page_id)


def test_invalid_navigation_target_is_rejected(
    main_window: MainWindow,
) -> None:
    with pytest.raises(ValueError, match="Unknown application page"):
        main_window.navigate_to("unknown")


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

    assert worlds.selection is blueprints.selection
    assert worlds.selection is main_window.project_selection
