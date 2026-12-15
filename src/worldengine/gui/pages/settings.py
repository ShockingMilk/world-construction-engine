"""Read-only application and storage settings overview."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from worldengine.application import ApplicationContext


class SettingsPage(QWidget):
    """Display resolved application configuration without modifying it."""

    def __init__(self, context: ApplicationContext) -> None:
        super().__init__()

        self.context = context
        self._value_labels: dict[str, QLabel] = {}

        self.setAccessibleName("Settings")
        self.setAccessibleDescription(
            "Read-only application, workspace, storage, and registry configuration."
        )

        root_layout = QVBoxLayout(self)

        heading_row = QHBoxLayout()

        introduction = QLabel(
            "Review the configuration and storage locations used by this "
            "WCE installation. These values are read-only."
        )
        introduction.setWordWrap(True)

        self.refresh_button = QPushButton("Refresh Status")
        self.refresh_button.setAccessibleName("Refresh Status")
        self.refresh_button.setAccessibleDescription(
            "Refresh the displayed configuration and path availability."
        )
        self.refresh_button.clicked.connect(self.refresh)

        heading_row.addWidget(introduction, 1)
        heading_row.addWidget(self.refresh_button)
        root_layout.addLayout(heading_row)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setAccessibleName("Settings information")

        content = QWidget()
        content_layout = QVBoxLayout(content)

        application_group = QGroupBox("Application")
        application_form = QFormLayout(application_group)
        self._add_value(application_form, "application_name", "Application")
        self._add_value(application_form, "application_version", "Version")
        self._add_value(application_form, "log_level", "Log level")
        self._add_value(application_form, "configuration_file", "Configuration file")
        self._add_value(application_form, "project_root", "Configuration base directory")

        storage_group = QGroupBox("Storage")
        storage_form = QFormLayout(storage_group)
        self._add_value(storage_form, "workspace_root", "Workspace root")
        self._add_value(storage_form, "workspace_status", "Workspace status")
        self._add_value(storage_form, "state_database", "Operational database")
        self._add_value(storage_form, "state_status", "Database status")
        self._add_value(storage_form, "logs_root", "Logs directory")
        self._add_value(storage_form, "temporary_root", "Temporary directory")
        self._add_value(storage_form, "data_root", "Asset data directory")
        self._add_value(storage_form, "storage_mode", "Asset storage mode")
        self._add_value(storage_form, "external_storage_root", "External storage root")
        self._add_value(storage_form, "external_storage_status", "External storage status")
        self._add_value(storage_form, "keep_state_internal", "Keep operational state internal")

        registry_group = QGroupBox("Registry")
        registry_form = QFormLayout(registry_group)
        self._add_value(registry_form, "registry_directory", "Registry directory")
        self._add_value(registry_form, "registry_status", "Registry status")

        content_layout.addWidget(application_group)
        content_layout.addWidget(storage_group)
        content_layout.addWidget(registry_group)
        content_layout.addStretch()

        scroll.setWidget(content)
        root_layout.addWidget(scroll, 1)

        self.refresh()

    def _add_value(self, layout: QFormLayout, key: str, label: str) -> None:
        value = QLabel()
        value.setWordWrap(True)
        value.setTextInteractionFlags(
            Qt.TextInteractionFlag.TextSelectableByMouse
            | Qt.TextInteractionFlag.TextSelectableByKeyboard
        )
        value.setAccessibleName(label)
        value.setAccessibleDescription(f"Resolved value for {label.lower()}.")
        self._value_labels[key] = value
        layout.addRow(label, value)

    @staticmethod
    def _path_status(path: Path, *, expected: str = "directory") -> str:
        """Inspect a path without creating or modifying it."""

        try:
            if not path.exists():
                return "Not created yet"

            if expected == "directory" and not path.is_dir():
                return "Path exists but is not a directory"

            if expected == "file" and not path.is_file():
                return "Path exists but is not a file"

        except OSError:
            return "Unable to inspect"

        return "Present"

    def refresh(self) -> None:
        """Refresh displayed values without initializing persistent services."""

        settings = self.context.settings
        config = settings.config
        storage = self.context.storage_layout
        external_root = settings.external_storage_root
        database_path = self.context.database_path

        if settings.config_path is None:
            config_path_text = "Built-in defaults; no configuration file loaded"
        else:
            config_path_text = str(settings.config_path)

        if external_root is None:
            external_path_text = "Not configured"
            external_status_text = "Not configured; project assets use workspace-managed storage"
        else:
            external_path_text = str(external_root)
            external_status_text = self._path_status(external_root)

        values = {
            "application_name": config.application.name,
            "application_version": config.application.version,
            "log_level": config.application.log_level,
            "configuration_file": config_path_text,
            "project_root": str(settings.project_root),
            "workspace_root": str(storage.workspace_root),
            "workspace_status": self._path_status(storage.workspace_root),
            "state_database": str(database_path),
            "state_status": self._path_status(database_path, expected="file"),
            "logs_root": str(storage.logs_root),
            "temporary_root": str(storage.temporary_root),
            "data_root": str(storage.data_root),
            "storage_mode": (
                "External managed storage"
                if storage.external_storage
                else "Workspace-managed storage"
            ),
            "external_storage_root": external_path_text,
            "external_storage_status": external_status_text,
            "keep_state_internal": ("Yes" if config.storage.keep_state_internal else "No"),
            "registry_directory": str(settings.registry_dir),
            "registry_status": self._path_status(settings.registry_dir),
        }

        for key, value in values.items():
            self._value_labels[key].setText(value)
