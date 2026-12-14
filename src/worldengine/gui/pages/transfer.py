"""Portable project import and export desktop workflow."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtWidgets import (
    QFileDialog,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from worldengine.application import (
    ApplicationContext,
    ProjectContractAdapter,
    ProjectTransferContractAdapter,
)
from worldengine.gui.state import ProjectSelection


class ProjectTransferPage(QWidget):
    """Export the active project or import a portable WCE archive."""

    def __init__(
        self,
        context: ApplicationContext,
        selection: ProjectSelection,
    ) -> None:
        super().__init__()
        self.context = context
        self.selection = selection
        self._transfer: ProjectTransferContractAdapter | None = None
        self._projects: ProjectContractAdapter | None = None

        layout = QVBoxLayout(self)

        self.project_label = QLabel("No project selected")
        layout.addWidget(self.project_label)

        actions = QHBoxLayout()
        self.export_button = QPushButton("Export Active Project…")
        self.import_button = QPushButton("Import Project Archive…")
        actions.addWidget(self.export_button)
        actions.addWidget(self.import_button)
        actions.addStretch()
        layout.addLayout(actions)

        self.output = QPlainTextEdit()
        self.output.setReadOnly(True)
        self.output.setPlaceholderText(
            "Project transfer results and archive locations will appear here."
        )
        layout.addWidget(self.output, 1)

        self.export_button.clicked.connect(self.choose_export)
        self.import_button.clicked.connect(self.choose_import)
        self.selection.changed.connect(self._project_changed)

        self._update_actions()

    @property
    def transfer(self) -> ProjectTransferContractAdapter:
        if self._transfer is None:
            self._transfer = ProjectTransferContractAdapter(self.context.project_transfer_service)
        return self._transfer

    @property
    def projects(self) -> ProjectContractAdapter:
        if self._projects is None:
            self._projects = ProjectContractAdapter(self.context.project_service)
        return self._projects

    def _project_changed(self, project: object) -> None:
        if project is None:
            self.project_label.setText("No project selected")
            self.output.setPlainText(
                "Select a project on the Worlds page to export it. "
                "Project archives can still be imported."
            )
        else:
            self.project_label.setText(f"Active project: {project.name}")
        self._update_actions()

    def _update_actions(self) -> None:
        self.export_button.setEnabled(self.selection.project_id is not None)
        self.import_button.setEnabled(True)

    def choose_export(self) -> None:
        project = self.selection.project
        if project is None:
            return

        selected, _ = QFileDialog.getSaveFileName(
            self,
            "Export WCE Project",
            f"{project.name}.zip",
            "WCE project archives (*.zip)",
        )
        if not selected:
            return

        destination = Path(selected)
        if destination.suffix.lower() != ".zip":
            destination = destination.with_suffix(".zip")

        self.export_to(destination)

    def export_to(self, archive_path: str | Path):
        """Export the active project to a new archive."""

        project_id = self.selection.project_id
        if project_id is None:
            raise ValueError("Select a project before exporting.")

        result = self.transfer.export_project(project_id, archive_path)
        self.output.setPlainText(
            "Project export completed.\n\n"
            f"Project ID: {result.project_id}\n"
            f"Archive: {result.archive_path}\n\n"
            "The existing project and its files were not modified."
        )
        return result

    def choose_import(self) -> None:
        selected, _ = QFileDialog.getOpenFileName(
            self,
            "Import WCE Project Archive",
            "",
            "WCE project archives (*.zip)",
        )
        if not selected:
            return

        archive = Path(selected)
        parent = QFileDialog.getExistingDirectory(
            self,
            "Choose the destination parent directory",
        )
        if not parent:
            return

        folder_name, accepted = QInputDialog.getText(
            self,
            "Project Destination",
            "New project folder name:",
            text=archive.stem,
        )
        if not accepted or not folder_name.strip():
            return

        storage_mode, accepted = QInputDialog.getItem(
            self,
            "Asset Storage Mode",
            "Choose storage for imported assets:",
            ["project", "external"],
            0,
            False,
        )
        if not accepted:
            return

        destination = Path(parent) / folder_name.strip()

        try:
            self.import_from(archive, destination, storage_mode=storage_mode)
        except Exception as exc:
            self._show_error("Project import failed", exc)

    def import_from(
        self,
        archive_path: str | Path,
        destination: str | Path,
        *,
        storage_mode: str = "project",
    ):
        """Import an archive and select the resulting project."""

        result = self.transfer.import_project(
            archive_path,
            destination,
            storage_mode=storage_mode,
        )

        project = result.project
        self.selection.select(project)

        self.output.setPlainText(
            "Project import completed.\n\n"
            f"Name: {project.name}\n"
            f"Project ID: {project.project_id}\n"
            f"Location: {project.project_path}\n"
            f"Storage mode: {result.storage_mode}\n\n"
            "The imported project is now the active project."
        )
        return result

    def _show_error(self, title: str, error: Exception) -> None:
        QMessageBox.critical(self, title, str(error))
