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
from worldengine.gui.pages.home import HomePage
from worldengine.gui.pages.placeholder import PlaceholderPage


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
        self.navigation_buttons: dict[str, QToolButton] = {}
        self.pages: dict[str, QWidget] = {}

        self.setWindowTitle("World Construction Engine")
        self.setMinimumSize(900, 600)
        self.resize(1180, 760)

        self._build_interface()
        self._apply_style()
        self.navigate_to("overview")

    def _build_interface(self) -> None:
        """Construct the main application layout."""

        central_widget = QWidget()
        central_widget.setObjectName("centralWidget")

        root_layout = QHBoxLayout(central_widget)
        root_layout.setContentsMargins(0, 0, 0, 0)
        root_layout.setSpacing(0)

        sidebar = self._build_sidebar()
        content = self._build_content()

        root_layout.addWidget(sidebar)
        root_layout.addWidget(content, 1)

        self.setCentralWidget(central_widget)

        self.statusBar().showMessage("Ready")

    def _build_sidebar(self) -> QWidget:
        """Build the primary application navigation."""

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
            button.setSizePolicy(
                button.sizePolicy().horizontalPolicy(),
                button.sizePolicy().verticalPolicy(),
            )
            button.clicked.connect(
                lambda checked=False, selected=page_id: self.navigate_to(selected)
            )

            self.navigation_buttons[page_id] = button
            layout.addWidget(button)

        layout.addStretch()

        version_label = QLabel("Desktop Preview")
        version_label.setObjectName("sidebarFooter")
        layout.addWidget(version_label)

        return sidebar

    def _build_content(self) -> QWidget:
        """Build the main page container."""

        container = QWidget()
        container.setObjectName("contentArea")

        layout = QVBoxLayout(container)
        layout.setContentsMargins(28, 24, 28, 24)
        layout.setSpacing(18)

        self.page_title = QLabel()
        self.page_title.setObjectName("pageTitle")

        self.page_stack = QStackedWidget()
        self.page_stack.setObjectName("pageStack")

        for page_id, title in self.PAGE_DEFINITIONS:
            if page_id == "overview":
                page = HomePage(self.context)
            else:
                page = PlaceholderPage(
                    title=title,
                    description=self._page_description(page_id),
                    milestone=self._page_milestone(page_id),
                )

            self.pages[page_id] = page
            self.page_stack.addWidget(page)

        layout.addWidget(self.page_title)
        layout.addWidget(self.page_stack, 1)

        return container

    @staticmethod
    def _page_description(page_id: str) -> str:
        descriptions = {
            "worlds": (
                "Create, open, inspect, and manage independent WCE projects. "
                "Project workflows are being integrated in the next milestone."
            ),
            "blueprints": (
                "Browse authoritative world blueprints, validate documents, "
                "and preview deterministic construction plans."
            ),
            "assets": ("Organize project assets, inspect metadata, and verify file integrity."),
            "construction": (
                "Review construction plans, task progress, artifacts, and project history."
            ),
            "settings": ("Review workspace, storage, registry, and application configuration."),
        }

        return descriptions.get(
            page_id,
            "This application area is not yet available.",
        )

    @staticmethod
    def _page_milestone(page_id: str) -> str:
        if page_id in {"worlds", "blueprints"}:
            return "Stage 4"

        if page_id in {"assets", "construction"}:
            return "Stage 5"

        return "Stage 6"

    def navigate_to(self, page_id: str) -> None:
        """Select an application page."""

        if page_id not in self.pages:
            raise ValueError(f"Unknown application page: {page_id}")

        page_index = list(self.pages).index(page_id)

        self.page_stack.setCurrentIndex(page_index)
        self.page_title.setText(dict(self.PAGE_DEFINITIONS)[page_id])

        for button_id, button in self.navigation_buttons.items():
            button.setChecked(button_id == page_id)

        self.statusBar().showMessage(
            f"Viewing {dict(self.PAGE_DEFINITIONS)[page_id]}",
            3000,
        )

    def _apply_style(self) -> None:
        """Apply the initial application visual style."""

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
            }

            #sidebar QToolButton:checked {
                background-color: #405b77;
                color: #ffffff;
                font-weight: 600;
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
            """
        )
