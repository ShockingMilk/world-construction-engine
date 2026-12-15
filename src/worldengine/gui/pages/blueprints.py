"""Project-scoped blueprint validation and construction plan preview."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtWidgets import (
    QComboBox,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from worldengine.application import ApplicationContext
from worldengine.gui.state import ProjectSelection


class BlueprintsPage(QWidget):
    """Discover, validate, and preview plans from project blueprints."""

    def __init__(
        self,
        context: ApplicationContext,
        selection: ProjectSelection,
    ) -> None:
        super().__init__()

        self.context = context
        self.selection = selection
        self._blueprint_paths: dict[str, Path] = {}

        layout = QVBoxLayout(self)
        toolbar = QHBoxLayout()

        self.project_label = QLabel("No project selected")
        self.refresh_button = QPushButton("Refresh Blueprints")
        self.add_button = QPushButton("Validate External Blueprint…")
        self.blueprint_combo = QComboBox()
        self.validate_button = QPushButton("Validate")
        self.preview_button = QPushButton("Preview Construction Plan")

        toolbar.addWidget(self.project_label, 1)
        toolbar.addWidget(self.refresh_button)
        layout.addLayout(toolbar)

        selection_row = QHBoxLayout()
        selection_row.addWidget(self.blueprint_combo, 1)
        selection_row.addWidget(self.validate_button)
        selection_row.addWidget(self.preview_button)
        layout.addLayout(selection_row)

        layout.addWidget(self.add_button)

        self.output = QPlainTextEdit()
        self.output.setReadOnly(True)
        self.output.setPlaceholderText(
            "Select a project to discover its blueprints. "
            "Validation and plan previews will appear here."
        )
        layout.addWidget(self.output, 1)

        self.refresh_button.clicked.connect(self.refresh)
        self.add_button.clicked.connect(self.validate_external)
        self.validate_button.clicked.connect(self.validate_selected)
        self.preview_button.clicked.connect(self.preview_selected)
        self.blueprint_combo.currentIndexChanged.connect(self._update_actions)
        self.selection.changed.connect(self._project_changed)

        self._project_changed(self.selection.project)

    def _project_changed(self, project: object) -> None:
        """Refresh project-specific blueprint state after selection changes."""

        self._clear_blueprints()

        if project is None:
            self.project_label.setText("No project selected")
            self.output.setPlainText("Select a project on the Worlds page.")
            return

        self.project_label.setText(f"Project: {project.name}")
        self.refresh()

    def refresh(self) -> None:
        """Discover YAML blueprint files in the selected project."""

        project_id = self.selection.project_id

        if project_id is None:
            self._project_changed(None)
            return

        try:
            inspection = self.context.project_service.inspect(project_id)
        except Exception as exc:
            self._clear_blueprints()
            self._show_error("Unable to inspect project", exc)
            return

        if not inspection.get("blueprint_valid", inspection["valid"]):
            errors = inspection.get(
                "blueprint_errors",
                inspection["errors"],
            )
            self.output.setPlainText(
                "The project's blueprint configuration is not valid:\n\n" + "\n".join(errors)
            )
            self._clear_blueprints()
            return

        directory_value = inspection.get("blueprint_directory")

        if not directory_value:
            self.output.setPlainText("The project does not have a configured blueprint directory.")
            self._clear_blueprints()
            return

        directory = Path(directory_value)

        try:
            # Older projects may not yet have this standard directory.
            # Creating the empty directory is safe and does not modify
            # the project manifest or any existing blueprint files.
            directory.mkdir(parents=True, exist_ok=True)
        except OSError as exc:
            self._clear_blueprints()
            self._show_error("Unable to prepare blueprint directory", exc)
            return

        if not directory.is_dir():
            self.output.setPlainText(
                f"Configured blueprint location is not a directory:\n{directory}"
            )
            self._clear_blueprints()
            return

        try:
            paths = sorted(
                path
                for path in directory.iterdir()
                if path.is_file() and path.suffix.lower() in {".yaml", ".yml"}
            )
        except OSError as exc:
            self._clear_blueprints()
            self._show_error("Unable to read blueprint directory", exc)
            return

        self.blueprint_combo.blockSignals(True)
        self.blueprint_combo.clear()
        self._blueprint_paths.clear()

        for path in paths:
            key = str(path.resolve())
            self._blueprint_paths[key] = path.resolve()
            self.blueprint_combo.addItem(path.name, key)

        self.blueprint_combo.blockSignals(False)

        messages: list[str] = []

        if paths:
            messages.append(f"Found {len(paths)} blueprint file(s) in:\n{directory}")
        else:
            messages.append(
                f"No YAML blueprints found in:\n{directory}\n\n"
                "Place a .yaml or .yml blueprint in this directory, "
                "then refresh."
            )

        if not inspection.get("asset_storage_valid", True):
            asset_errors = inspection.get("asset_storage_errors", [])
            messages.extend(
                [
                    "",
                    "Asset storage warning:",
                    *asset_errors,
                    "",
                    "Blueprint discovery and validation remain available. "
                    "Configure or restore external asset storage before "
                    "performing operations that require managed assets.",
                ]
            )

        self.output.setPlainText("\n".join(messages))
        self._update_actions()

    def _clear_blueprints(self) -> None:
        """Remove discovered blueprints and invalidate their selections."""

        self.blueprint_combo.blockSignals(True)
        self.blueprint_combo.clear()
        self.blueprint_combo.blockSignals(False)
        self._blueprint_paths.clear()
        self._update_actions()

    def _selected_path(self) -> Path | None:
        """Return the selected project blueprint path."""

        key = self.blueprint_combo.currentData()

        if key is None:
            return None

        return self._blueprint_paths.get(str(key))

    def _update_actions(self) -> None:
        """Enable actions only when their required selection exists."""

        has_project = self.selection.project_id is not None
        has_blueprint = self._selected_path() is not None

        self.refresh_button.setEnabled(has_project)
        self.add_button.setEnabled(has_project)
        self.validate_button.setEnabled(has_blueprint)
        self.preview_button.setEnabled(has_blueprint)

    def validate_selected(self) -> None:
        """Validate the selected project blueprint."""

        path = self._selected_path()

        if path is None:
            return

        self._validate_path(path)

    def validate_external(self) -> None:
        """Validate a YAML blueprint selected outside the project."""

        selected, _ = QFileDialog.getOpenFileName(
            self,
            "Select a YAML blueprint",
            "",
            "YAML files (*.yaml *.yml)",
        )

        if not selected:
            return

        self._validate_path(Path(selected).resolve())

    def _validate_path(self, path: Path) -> None:
        """Validate a blueprint without creating construction tasks."""

        try:
            blueprint = self.context.blueprint_service.validate(path)
        except Exception as exc:
            self.output.setPlainText(f"Blueprint validation failed:\n{path}\n\n{exc}")
            QMessageBox.warning(
                self,
                "Blueprint Validation Failed",
                str(exc),
            )
            return

        self.output.setPlainText(
            "Blueprint validation successful\n\n"
            f"File: {path}\n"
            f"Name: {blueprint.name}\n"
            f"ID: {blueprint.id}\n"
            f"Schema version: {blueprint.schema_version}\n"
            f"Regions: {len(blueprint.regions)}\n"
            f"Units: {blueprint.units}\n\n"
            "The document passed the existing WCE blueprint model validation."
        )

    def preview_selected(self) -> None:
        """Generate a read-only construction plan preview."""

        path = self._selected_path()
        project_id = self.selection.project_id

        if path is None or project_id is None:
            return

        try:
            blueprint = self.context.blueprint_service.validate(path)
            plan = self.context.planning_service.create_from_blueprint(
                blueprint,
                project_id=project_id,
            )
        except Exception as exc:
            self._show_error(
                "Unable to create construction plan preview",
                exc,
            )
            return

        lines = [
            "Construction Plan Preview",
            "",
            f"Project ID: {project_id}",
            f"Blueprint: {plan.blueprint_name}",
            f"Blueprint ID: {plan.blueprint_id}",
            f"Plan ID: {plan.id}",
            f"Schema version: {plan.schema_version}",
            f"Blueprint fingerprint: {plan.blueprint_fingerprint}",
            f"Steps: {len(plan.steps)}",
            "",
            "Execution order:",
        ]

        for index, step in enumerate(plan.steps, start=1):
            dependencies = ", ".join(step.dependencies) or "None"

            lines.extend(
                [
                    f"{index}. {step.title}",
                    f"   Step ID: {step.id}",
                    f"   Domain: {step.domain}",
                    f"   Target: {step.target_id}",
                    f"   Artifact type: {step.artifact_type}",
                    f"   Dependencies: {dependencies}",
                    "",
                ]
            )

        lines.extend(
            [
                "Preview only: no construction tasks or artifacts were created.",
                "The plan is deterministic and can be imported in a later workflow.",
            ]
        )

        self.output.setPlainText("\n".join(lines))

    def _show_error(self, title: str, error: Exception) -> None:
        """Display a user-facing operation error."""

        self.output.setPlainText(f"{title}:\n\n{error}")
        QMessageBox.critical(self, title, str(error))
