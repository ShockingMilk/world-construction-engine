"""Main desktop application window."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QStackedWidget,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from worldengine.application import ApplicationContext
from worldengine.gui.pages.blueprints import BlueprintsPage
from worldengine.gui.pages.home import HomePage
from worldengine.gui.pages.placeholder import PlaceholderPage
from worldengine.gui.pages.worlds import WorldsPage
from worldengine.gui.state import ProjectSelection


class MainWindow(QMainWindow):
    """Primary WCE desktop application window."""

    PAGE_DEFINITIONS = (
        ("overview", "Overview"),
        ("worlds", "Worlds"),
        ("blueprints", "Blueprints"),
        ("assets", "Asset Library"),
        ("construction", "Construction"),
        ("settings", "Settings"),
    )

    def __init__(self, context: ApplicationContext) -> None:
        super().__init__()

        self.context = context
        self.project_selection = ProjectSelection()
        self.navigation_buttons: dict[str, QToolButton] = {}
        self.pages: dict[str, QWidget] = {}

        self.setWindowTitle("World Construction Engine")
        self.setMinimumSize(900, 600)
        self.resize(1180, 760)

        self._build_interface()
        self._apply_style()
        self.navigate_to("overview")

    def _build_interface(self) -> None:
        central_widget = QWidget()
        central_widget.setObjectName("centralWidget")

        root_layout = QHBoxLayout(central_widget)
        root_layout.setContentsMargins(0, 0, 0, 0)
        root_layout.setSpacing(0)

        root_layout.addWidget(self._build_sidebar())
        root_layout.addWidget(self._build_content(), 1)

        self.setCentralWidget(central_widget)
        self.statusBar().showMessage("Ready")

    def _build_sidebar(self) -> QWidget:
        sidebar = QFrame()
        sidebar.setObjectName("sidebar")
        sidebar.setFixedWidth(210)

        layout = QVBoxLayout(sidebar)
        layout.setContentsMargins(14, 20, 14, 16)
        layout.setSpacing(8)

        brand = QLabel("WCE")
        brand.setObjectName("brandTitle")

        subtitle = QLabel("World Construction Engine")
        subtitle.setObjectName("brandSubtitle")
        subtitle.setWordWrap(True)

        layout.addWidget(brand)
        layout.addWidget(subtitle)
        layout.addSpacing(24)

        for page_id, title in self.PAGE_DEFINITIONS:
            button = QToolButton()
            button.setText(title)
            button.setObjectName(f"navigation_{page_id}")
            button.setAccessibleName(f"Navigate to {title}")
            button.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextOnly)
            button.setCheckable(True)
            button.setAutoExclusive(False)
            button.setMinimumHeight(42)
            button.clicked.connect(
                lambda checked=False, selected=page_id: self.navigate_to(selected)
            )

            self.navigation_buttons[page_id] = button
            layout.addWidget(button)

        layout.addStretch()

        footer = QLabel("Desktop Preview")
        footer.setObjectName("sidebarFooter")
        layout.addWidget(footer)

        return sidebar

    def _build_content(self) -> QWidget:
        container = QWidget()
        container.setObjectName("contentArea")

        layout = QVBoxLayout(container)
        layout.setContentsMargins(28, 24, 28, 24)
        layout.setSpacing(18)

        self.page_title = QLabel()
        self.page_title.setObjectName("pageTitle")

        self.page_stack = QStackedWidget()
        self.page_stack.setObjectName("pageStack")

        self.pages = {
            "overview": HomePage(self.context),
            "worlds": WorldsPage(self.context, self.project_selection),
            "blueprints": BlueprintsPage(self.context, self.project_selection),
            "assets": PlaceholderPage(
                title="Asset Library",
                description=(
                    "Browse project assets, inspect metadata, import files, "
                    "and verify file integrity."
                ),
                milestone="Stage 5",
            ),
            "construction": PlaceholderPage(
                title="Construction",
                description=(
                    "Review persistent construction plans, task progress, "
                    "artifacts, and reconciliation history."
                ),
                milestone="Stage 5",
            ),
            "settings": PlaceholderPage(
                title="Settings",
                description=(
                    "Review and manage application, workspace, storage, and registry configuration."
                ),
                milestone="Stage 6",
            ),
        }

        for page_id, _ in self.PAGE_DEFINITIONS:
            self.page_stack.addWidget(self.pages[page_id])

        layout.addWidget(self.page_title)
        layout.addWidget(self.page_stack, 1)

        return container

    def navigate_to(self, page_id: str) -> None:
        """Display the requested application page."""

        if page_id not in self.pages:
            raise ValueError(f"Unknown application page: {page_id}")

        page_index = list(self.pages).index(page_id)
        title = dict(self.PAGE_DEFINITIONS)[page_id]

        self.page_stack.setCurrentIndex(page_index)
        self.page_title.setText(title)

        for button_id, button in self.navigation_buttons.items():
            button.setChecked(button_id == page_id)

        self.statusBar().showMessage(f"Viewing {title}", 3000)

    def _apply_style(self) -> None:
        """Apply the shared desktop visual theme."""

        self.setStyleSheet(
            """
            QWidget {
                font-family: "Segoe UI", "Helvetica Neue", sans-serif;
                font-size: 13px;
            }

            QMainWindow,
            #centralWidget {
                background-color: #f5f6f8;
            }

            #sidebar {
                background-color: #202a36;
                color: #ffffff;
            }

            #brandTitle {
                color: #ffffff;
                font-size: 27px;
                font-weight: 700;
            }

            #brandSubtitle {
                color: #c2ccd6;
                font-size: 11px;
            }

            #sidebarFooter {
                color: #aeb9c5;
                font-size: 11px;
            }

            #sidebar QToolButton {
                background-color: transparent;
                color: #e6edf4;
                text-align: left;
                padding: 9px 12px;
                border: none;
                border-radius: 6px;
            }

            #sidebar QToolButton:hover {
                background-color: #354456;
                color: #ffffff;
            }

            #sidebar QToolButton:checked {
                background-color: #405b77;
                color: #ffffff;
                font-weight: 600;
            }

            #sidebar QToolButton:focus {
                border: 2px solid #8bb9e8;
            }

            #pageTitle {
                color: #202a36;
                font-size: 25px;
                font-weight: 650;
            }

            #contentArea {
                background-color: #f5f6f8;
            }

            QStatusBar {
                background-color: #ffffff;
                color: #526171;
            }

            QPushButton {
                min-height: 30px;
                padding: 4px 10px;
                color: #202a36;
                background-color: #ffffff;
                border: 1px solid #c7d0da;
                border-radius: 4px;
            }

            QPushButton:hover {
                background-color: #e8eef5;
                color: #172b4d;
            }

            QPushButton:pressed {
                background-color: #d5e1ee;
                color: #172b4d;
            }

            QPushButton:disabled {
                color: #8793a0;
                background-color: #edf0f3;
            }

            QPushButton:focus,
            QToolButton:focus,
            QComboBox:focus,
            QLineEdit:focus {
                border: 2px solid #4b83b5;
            }

            QTableWidget,
            QPlainTextEdit,
            QComboBox,
            QLineEdit {
                background-color: #ffffff;
                color: #202a36;
                selection-background-color: #cfe2f5;
                selection-color: #172b4d;
            }

            QComboBox {
                min-height: 28px;
                padding: 3px 8px;
                border: 1px solid #c7d0da;
                border-radius: 4px;
            }

            QComboBox::drop-down {
                width: 24px;
                border-left: 1px solid #c7d0da;
            }

            QComboBox QAbstractItemView {
                background-color: #ffffff;
                color: #202a36;
                selection-background-color: #dbeafe;
                selection-color: #172b4d;
                border: 1px solid #aeb9c5;
                outline: none;
            }

            QComboBox QAbstractItemView::item {
                min-height: 26px;
                padding: 4px 8px;
                color: #202a36;
                background-color: #ffffff;
            }

            QComboBox QAbstractItemView::item:hover {
                color: #172b4d;
                background-color: #e4edf7;
            }

            QComboBox QAbstractItemView::item:selected {
                color: #172b4d;
                background-color: #dbeafe;
            }

            QComboBox QAbstractItemView::item:disabled {
                color: #929ba5;
                background-color: #f1f3f5;
            }

            QTableWidget {
                gridline-color: #e1e6eb;
                alternate-background-color: #f7f9fb;
            }

            QHeaderView::section {
                background-color: #e9edf2;
                color: #263545;
                padding: 6px;
                border: none;
                border-bottom: 1px solid #c7d0da;
                font-weight: 600;
            }
            """
        )
