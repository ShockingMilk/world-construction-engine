"""Main desktop application window."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QKeySequence, QShortcut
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
from worldengine.gui.accessibility import configure_page_accessibility
from worldengine.gui.pages.assets import AssetLibraryPage
from worldengine.gui.pages.blueprints import BlueprintsPage
from worldengine.gui.pages.construction import ConstructionPage
from worldengine.gui.pages.home import HomePage
from worldengine.gui.pages.settings import SettingsPage
from worldengine.gui.pages.transfer import ProjectTransferPage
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
        ("transfer", "Project Transfer"),
    )

    PAGE_ACCESSIBILITY = {
        "overview": {
            "description": "Application overview and workspace information.",
        },
        "worlds": {
            "description": "Create, open, inspect, and manage WCE projects.",
            "table_names": {"table": "Registered projects"},
            "control_names": {"details": "Project details"},
        },
        "blueprints": {
            "description": (
                "Discover project blueprints, validate them, and preview construction plans."
            ),
            "control_names": {
                "blueprint_combo": "Project blueprint",
                "output": "Blueprint validation and plan preview results",
            },
        },
        "assets": {
            "description": ("Browse, import, inspect, verify, and remove project assets."),
            "table_names": {"table": "Project assets"},
            "control_names": {
                "query_input": "Search project assets",
                "category_input": "Filter assets by category",
                "tag_input": "Filter assets by tag",
                "details": "Asset details and operation results",
            },
        },
        "construction": {
            "description": (
                "Import construction plans, inspect tasks and artifacts, "
                "and reconcile blueprint versions."
            ),
            "table_names": {"task_table": "Construction tasks"},
            "control_names": {
                "blueprint_combo": "Blueprint to import",
                "old_blueprint_combo": "Previous blueprint version",
                "new_blueprint_combo": "New blueprint version",
                "plan_id_input": "Persistent construction plan ID",
                "status_combo": "New task status",
                "output": "Construction plan and operation results",
            },
        },
        "settings": {
            "description": (
                "Read-only application, workspace, storage, and registry configuration."
            ),
        },
        "transfer": {
            "description": ("Export projects and import portable WCE project archives."),
            "control_names": {"output": "Project transfer results"},
        },
    }

    def __init__(self, context: ApplicationContext) -> None:
        super().__init__()

        self.context = context
        self.project_selection = ProjectSelection()
        self.navigation_buttons: dict[str, QToolButton] = {}
        self.navigation_shortcuts: dict[str, QShortcut] = {}
        self.pages: dict[str, QWidget] = {}

        self.setWindowTitle("World Construction Engine")
        self.setAccessibleName("World Construction Engine desktop application")
        self.setAccessibleDescription(
            "Manage WCE projects, blueprints, assets, construction, and settings."
        )
        self.setMinimumSize(900, 600)
        self.resize(1180, 760)

        self._build_interface()
        self._build_navigation_shortcuts()
        self._configure_accessibility()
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
        self.statusBar().setAccessibleName("Application status")
        self.statusBar().showMessage("Ready")

    def _build_sidebar(self) -> QWidget:
        sidebar = QFrame()
        sidebar.setObjectName("sidebar")
        sidebar.setAccessibleName("Main navigation")
        sidebar.setMinimumWidth(190)
        sidebar.setMaximumWidth(250)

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
            button.setAccessibleDescription(f"Open the {title} page.")
            button.setToolTip(title)
            button.setStatusTip(f"Open {title}")
            button.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextOnly)
            button.setCheckable(True)
            button.setAutoExclusive(False)
            button.setMinimumHeight(42)
            button.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
            button.clicked.connect(
                lambda checked=False, selected=page_id: self.navigate_to(selected)
            )

            self.navigation_buttons[page_id] = button
            layout.addWidget(button)

        layout.addStretch()

        footer = QLabel("Desktop Application")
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
        self.page_title.setAccessibleName("Current page")

        self.page_stack = QStackedWidget()
        self.page_stack.setObjectName("pageStack")
        self.page_stack.setAccessibleName("Application pages")

        # Keep dictionary insertion order identical to PAGE_DEFINITIONS.
        self.pages = {
            "overview": HomePage(self.context),
            "worlds": WorldsPage(self.context, self.project_selection),
            "blueprints": BlueprintsPage(self.context, self.project_selection),
            "assets": AssetLibraryPage(self.context, self.project_selection),
            "construction": ConstructionPage(self.context, self.project_selection),
            "settings": SettingsPage(self.context),
            "transfer": ProjectTransferPage(self.context, self.project_selection),
        }

        for page_id, _ in self.PAGE_DEFINITIONS:
            self.page_stack.addWidget(self.pages[page_id])

        layout.addWidget(self.page_title)
        layout.addWidget(self.page_stack, 1)

        return container

    def _build_navigation_shortcuts(self) -> None:
        """Register predictable keyboard shortcuts for primary navigation."""

        for index, (page_id, title) in enumerate(self.PAGE_DEFINITIONS, start=1):
            shortcut = QShortcut(QKeySequence(f"Ctrl+{index}"), self)
            shortcut.setContext(Qt.ShortcutContext.WindowShortcut)
            shortcut.setWhatsThis(f"Navigate to {title}.")
            shortcut.activated.connect(
                lambda selected=page_id: self.navigate_to(
                    selected,
                    focus_navigation=True,
                )
            )

            self.navigation_shortcuts[page_id] = shortcut
            self.navigation_buttons[page_id].setToolTip(f"{title} (Ctrl+{index})")
            self.navigation_buttons[page_id].setAccessibleDescription(
                f"Open the {title} page. Keyboard shortcut: Ctrl+{index}."
            )

    def _configure_accessibility(self) -> None:
        """Apply consistent accessible names and descriptions to every page."""

        for page_id, title in self.PAGE_DEFINITIONS:
            options = self.PAGE_ACCESSIBILITY[page_id]
            configure_page_accessibility(
                self.pages[page_id],
                page_name=title,
                description=options["description"],
                control_names=options.get("control_names"),
                table_names=options.get("table_names"),
            )

    def navigate_to(
        self,
        page_id: str,
        *,
        focus_navigation: bool = False,
    ) -> None:
        """Display the requested application page."""

        if page_id not in self.pages:
            raise ValueError(f"Unknown application page: {page_id}")

        page_index = [item[0] for item in self.PAGE_DEFINITIONS].index(page_id)
        title = dict(self.PAGE_DEFINITIONS)[page_id]

        self.page_stack.setCurrentIndex(page_index)
        self.page_title.setText(title)

        for button_id, button in self.navigation_buttons.items():
            button.setChecked(button_id == page_id)

        if focus_navigation:
            self.navigation_buttons[page_id].setFocus(Qt.FocusReason.ShortcutFocusReason)

        shortcut = self.navigation_shortcuts[page_id].key().toString()
        self.statusBar().showMessage(
            f"Viewing {title} — {shortcut}",
            3000,
        )

    def _apply_style(self) -> None:
        """Apply the shared desktop visual theme."""

        self.setStyleSheet(
            """
            QWidget {
                font-family: "Segoe UI", "Helvetica Neue", sans-serif;
                font-size: 10pt;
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
                font-size: 20pt;
                font-weight: 700;
            }

            #brandSubtitle {
                color: #c2ccd6;
                font-size: 9pt;
            }

            #sidebarFooter {
                color: #aeb9c5;
                font-size: 9pt;
            }

            #sidebar QToolButton {
                background-color: transparent;
                color: #e6edf4;
                text-align: left;
                padding: 9px 12px;
                border: 1px solid transparent;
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
                border: 2px solid #a9d0f5;
            }

            #pageTitle {
                color: #202a36;
                font-size: 18pt;
                font-weight: 650;
            }

            #contentArea {
                background-color: #f5f6f8;
            }

            QStatusBar {
                background-color: #ffffff;
                color: #263545;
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
            QLineEdit:focus,
            QPlainTextEdit:focus,
            QTableWidget:focus {
                border: 2px solid #28669c;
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
