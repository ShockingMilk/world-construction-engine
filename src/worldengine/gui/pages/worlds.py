"""Project management desktop workflow."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from worldengine.application import (
    ApplicationContext,
    ProjectContractAdapter,
)
from worldengine.gui.state import ProjectSelection


class ProjectDialog(QDialog):
    """Collect explicit project creation details."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Create WCE Project")
        self.setMinimumWidth(480)

        layout = QFormLayout(self)

        self.name_input = QLineEdit()
        self.description_input = QPlainTextEdit()
        self.description_input.setMaximumHeight(100)

        path_row = QHBoxLayout()
        self.path_input = QLineEdit()

        browse = QPushButton("Browse…")
        browse.clicked.connect(self._browse)

        path_row.addWidget(self.path_input, 1)
        path_row.addWidget(browse)

        self.storage_mode = QComboBox()
        self.storage_mode.addItem("Project-local assets", "project")
        self.storage_mode.addItem("External managed assets", "external")

        layout.addRow("Project name", self.name_input)
        layout.addRow("Description", self.description_input)
        layout.addRow("Project directory", path_row)
        layout.addRow("Asset storage", self.storage_mode)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)

        layout.addRow(buttons)

    def _browse(self) -> None:
        selected = QFileDialog.getExistingDirectory(
            self,
            "Choose project parent directory",
        )

        if selected:
            project_name = self.name_input.text().strip()
            self.path_input.setText(str(Path(selected) / project_name))

    def values(self) -> tuple[str, str, Path, str]:
        """Return validated project creation values."""

        name = self.name_input.text().strip()
        path_text = self.path_input.text().strip()
        description = self.description_input.toPlainText().strip()
        storage_mode = str(self.storage_mode.currentData())

        if not name:
            raise ValueError("A project name is required.")

        if not path_text:
            raise ValueError("Choose a project directory.")

        path = Path(path_text).expanduser()

        return name, description, path, storage_mode


class WorldsPage(QWidget):
    """Create, register, inspect, update, and select WCE projects."""

    def __init__(
        self,
        context: ApplicationContext,
        selection: ProjectSelection,
    ) -> None:
        super().__init__()

        self.context = context
        self.selection = selection

        # Keep project persistence lazy. Accessing context.project_service
        # initializes the project store, so defer adapter construction until
        # the user performs an operation that actually needs it.
        self._projects: ProjectContractAdapter | None = None

        layout = QVBoxLayout(self)
        toolbar = QHBoxLayout()

        self.create_button = QPushButton("Create Project")
        self.open_button = QPushButton("Open Existing Project")
        self.refresh_button = QPushButton("Refresh")
        self.inspect_button = QPushButton("Inspect")
        self.edit_button = QPushButton("Edit Details")
        self.unregister_button = QPushButton("Remove Registration")

        for button in (
            self.create_button,
            self.open_button,
            self.refresh_button,
            self.inspect_button,
            self.edit_button,
            self.unregister_button,
        ):
            toolbar.addWidget(button)

        layout.addLayout(toolbar)

        self.table = QTableWidget(0, 5)
        self.table.setHorizontalHeaderLabels(
            ["Name", "Project ID", "Location", "Available", "Created"]
        )
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.horizontalHeader().setStretchLastSection(True)

        layout.addWidget(self.table, 1)

        self.details = QLabel("Select a project to inspect its details.")
        self.details.setWordWrap(True)

        layout.addWidget(self.details)

        self.create_button.clicked.connect(self.create_project)
        self.open_button.clicked.connect(self.open_project)
        self.refresh_button.clicked.connect(self.refresh)
        self.inspect_button.clicked.connect(self.inspect_selected)
        self.edit_button.clicked.connect(self.edit_selected)
        self.unregister_button.clicked.connect(self.unregister_selected)

        self.table.itemSelectionChanged.connect(self._selection_changed)

        # Do not refresh here. Loading the project list would initialize
        # persistence during GUI startup.
        self.details.setText(
            "Select Refresh to load projects registered with this WCE installation."
        )

    @property
    def projects(self) -> ProjectContractAdapter:
        """Return the project adapter, initializing it on first use."""

        if self._projects is None:
            self._projects = ProjectContractAdapter(self.context.project_service)

        return self._projects

    def refresh(self) -> None:
        """Reload the registered project list."""

        try:
            result = self.projects.list()
        except Exception as exc:
            self._show_error("Unable to list projects", exc)
            return

        self.table.setRowCount(0)

        for project in result.projects:
            row = self.table.rowCount()
            self.table.insertRow(row)

            values = (
                project.name,
                project.project_id,
                project.project_path,
                "Yes" if project.available else "No",
                project.created_at,
            )

            for column, value in enumerate(values):
                item = QTableWidgetItem(str(value))
                item.setData(32, project.project_id)
                self.table.setItem(row, column, item)

        self.table.resizeColumnsToContents()
        self._restore_selection()

    def _restore_selection(self) -> None:
        """Restore the currently active project selection."""

        project_id = self.selection.project_id

        if project_id is None:
            return

        self._select_project(project_id)

    def _selected_project_id(self) -> str | None:
        """Return the selected project ID, if any."""

        row = self.table.currentRow()

        if row < 0:
            return None

        item = self.table.item(row, 1)

        return None if item is None else item.text()

    def _selection_changed(self) -> None:
        """Update shared project selection when the table selection changes."""

        project_id = self._selected_project_id()

        if project_id is None:
            return

        try:
            project = self.projects.get(project_id)
        except Exception as exc:
            self._show_error("Unable to retrieve project", exc)
            return

        self.selection.select(project)

        self.details.setText(
            f"{project.name}\n"
            f"ID: {project.project_id}\n"
            f"Location: {project.project_path}\n"
            f"Available: {'Yes' if project.available else 'No'}"
        )

    def create_project(self) -> None:
        """Create and register a new project."""

        dialog = ProjectDialog(self)

        if dialog.exec() != QDialog.DialogCode.Accepted:
            return

        try:
            name, description, path, storage_mode = dialog.values()

            project = self.projects.create(
                path,
                name=name,
                description=description,
                storage_mode=storage_mode,
            )
        except Exception as exc:
            self._show_error("Unable to create project", exc)
            return

        self.selection.select(project)
        self.refresh()
        self._select_project(project.project_id)

        QMessageBox.information(
            self,
            "Project Created",
            f"Project '{project.name}' was created successfully.",
        )

    def open_project(self) -> None:
        """Register an existing project directory."""

        selected = QFileDialog.getExistingDirectory(
            self,
            "Select an existing WCE project directory",
        )

        if not selected:
            return

        try:
            project = self.projects.open(selected)
        except Exception as exc:
            self._show_error("Unable to open project", exc)
            return

        self.selection.select(project)
        self.refresh()
        self._select_project(project.project_id)

    def _select_project(self, project_id: str) -> None:
        """Select a project row by its project ID."""

        for row in range(self.table.rowCount()):
            item = self.table.item(row, 1)

            if item is not None and item.text() == project_id:
                self.table.selectRow(row)
                self.table.setCurrentCell(row, 0)
                return

    def inspect_selected(self) -> None:
        """Display project validation and directory information."""

        project_id = self._selected_project_id()

        if project_id is None:
            QMessageBox.information(
                self,
                "Select Project",
                "Select a project first.",
            )
            return

        try:
            result = self.projects.inspect(project_id)
        except Exception as exc:
            self._show_error("Project inspection failed", exc)
            return

        manifest = result.manifest or {}
        project_data = manifest.get("project", {})

        blueprints = result.blueprint_directory or "Unavailable"
        assets = result.asset_directory or "Unavailable"

        lines = [
            f"Project: {result.project.name}",
            f"Project ID: {result.project.project_id}",
            f"Location: {result.project.project_path}",
            f"Valid: {'Yes' if result.valid else 'No'}",
            f"Blueprint directory: {blueprints}",
            f"Asset directory: {assets}",
            f"Description: {project_data.get('description', '')}",
        ]

        if result.errors:
            lines.append("\nValidation errors:")
            lines.extend(f"• {error}" for error in result.errors)

        self.details.setText("\n".join(lines))

    def edit_selected(self) -> None:
        """Edit project metadata."""

        project_id = self._selected_project_id()

        if project_id is None:
            QMessageBox.information(
                self,
                "Select Project",
                "Select a project first.",
            )
            return

        try:
            current = self.projects.get(project_id)
        except Exception as exc:
            self._show_error("Unable to retrieve project", exc)
            return

        dialog = QDialog(self)
        dialog.setWindowTitle("Edit Project Details")

        form = QFormLayout(dialog)

        name = QLineEdit(current.name)
        description = QPlainTextEdit(current.description)
        description.setMaximumHeight(100)

        form.addRow("Name", name)
        form.addRow("Description", description)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(dialog.accept)
        buttons.rejected.connect(dialog.reject)

        form.addRow(buttons)

        if dialog.exec() != QDialog.DialogCode.Accepted:
            return

        if not name.text().strip():
            QMessageBox.warning(
                self,
                "Invalid Name",
                "Project name cannot be empty.",
            )
            return

        try:
            updated = self.projects.update(
                project_id,
                name=name.text().strip(),
                description=description.toPlainText().strip(),
            )
        except Exception as exc:
            self._show_error("Unable to update project", exc)
            return

        self.selection.select(updated)
        self.refresh()
        self._select_project(project_id)

    def unregister_selected(self) -> None:
        """Remove a project registration without deleting project files."""

        project_id = self._selected_project_id()

        if project_id is None:
            QMessageBox.information(
                self,
                "Select Project",
                "Select a project first.",
            )
            return

        answer = QMessageBox.question(
            self,
            "Remove Project Registration",
            "Remove this project from the local WCE project list?\n\n"
            "Project files will NOT be deleted.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.Cancel,
            QMessageBox.StandardButton.Cancel,
        )

        if answer != QMessageBox.StandardButton.Yes:
            return

        try:
            self.projects.remove_registration(project_id)
        except Exception as exc:
            self._show_error("Unable to remove registration", exc)
            return

        if self.selection.project_id == project_id:
            self.selection.select(None)

        self.details.setText("Project registration removed. Project files were preserved.")

        self.refresh()

    def _show_error(self, title: str, error: Exception) -> None:
        """Display a user-facing operation error."""

        QMessageBox.critical(self, title, str(error))
