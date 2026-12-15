"""Persistent construction workflow desktop page."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox,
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
    ArtifactContractAdapter,
    ConstructionContractAdapter,
)
from worldengine.gui.state import ProjectSelection


class ConstructionPage(QWidget):
    """Import plans, inspect tasks, and reconcile blueprint revisions."""

    def __init__(
        self,
        context: ApplicationContext,
        selection: ProjectSelection,
    ) -> None:
        super().__init__()
        self.context = context
        self.selection = selection
        self._construction: ConstructionContractAdapter | None = None
        self._artifacts: ArtifactContractAdapter | None = None
        self._blueprint_paths: dict[str, Path] = {}

        layout = QVBoxLayout(self)

        self.project_label = QLabel("No project selected")
        layout.addWidget(self.project_label)

        blueprint_row = QHBoxLayout()
        self.blueprint_combo = QComboBox()
        self.refresh_blueprints_button = QPushButton("Refresh Blueprints")
        self.import_button = QPushButton("Import Selected Plan")
        blueprint_row.addWidget(self.blueprint_combo, 1)
        blueprint_row.addWidget(self.refresh_blueprints_button)
        blueprint_row.addWidget(self.import_button)
        layout.addLayout(blueprint_row)

        reconcile_row = QHBoxLayout()
        self.old_blueprint_combo = QComboBox()
        self.new_blueprint_combo = QComboBox()
        self.reconcile_button = QPushButton("Reconcile Versions")
        reconcile_row.addWidget(QLabel("Previous version"))
        reconcile_row.addWidget(self.old_blueprint_combo, 1)
        reconcile_row.addWidget(QLabel("New version"))
        reconcile_row.addWidget(self.new_blueprint_combo, 1)
        reconcile_row.addWidget(self.reconcile_button)
        layout.addLayout(reconcile_row)

        plan_row = QHBoxLayout()
        self.plan_id_input = QLineEdit()
        self.plan_id_input.setPlaceholderText("Persistent construction plan ID")
        self.inspect_button = QPushButton("Inspect Plan")
        plan_row.addWidget(self.plan_id_input, 1)
        plan_row.addWidget(self.inspect_button)
        layout.addLayout(plan_row)

        self.task_table = QTableWidget(0, 5)
        self.task_table.setHorizontalHeaderLabels(
            ["Step", "Task", "Status", "Task ID", "Description"]
        )
        self.task_table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.task_table.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        self.task_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.task_table.horizontalHeader().setStretchLastSection(True)
        layout.addWidget(self.task_table, 1)

        status_row = QHBoxLayout()
        self.status_combo = QComboBox()
        for status in ("queued", "running", "blocked", "completed", "failed"):
            self.status_combo.addItem(status.title(), status)
        self.update_status_button = QPushButton("Update Selected Task")
        status_row.addWidget(QLabel("New task status"))
        status_row.addWidget(self.status_combo)
        status_row.addWidget(self.update_status_button)
        status_row.addStretch()
        layout.addLayout(status_row)

        self.output = QPlainTextEdit()
        self.output.setReadOnly(True)
        self.output.setMaximumHeight(190)
        self.output.setPlaceholderText(
            "Plan imports, task state, artifact associations, and "
            "reconciliation results will appear here."
        )
        layout.addWidget(self.output)

        self.refresh_blueprints_button.clicked.connect(self.refresh)
        self.import_button.clicked.connect(self.import_selected)
        self.inspect_button.clicked.connect(self.inspect_selected_plan)
        self.reconcile_button.clicked.connect(self.reconcile_selected)
        self.update_status_button.clicked.connect(self.update_selected_task)
        self.task_table.itemSelectionChanged.connect(self._update_actions)
        self.blueprint_combo.currentIndexChanged.connect(self._update_actions)
        self.old_blueprint_combo.currentIndexChanged.connect(self._update_actions)
        self.new_blueprint_combo.currentIndexChanged.connect(self._update_actions)
        self.plan_id_input.textChanged.connect(self._update_actions)
        self.selection.changed.connect(self._project_changed)

        self._update_actions()

    @property
    def construction(self) -> ConstructionContractAdapter:
        if self._construction is None:
            self._construction = ConstructionContractAdapter(self.context.construction_service)
        return self._construction

    @property
    def artifacts(self) -> ArtifactContractAdapter:
        if self._artifacts is None:
            self._artifacts = ArtifactContractAdapter(self.context.artifact_service)
        return self._artifacts

    def _project_changed(self, project: object) -> None:
        """Discard project-specific state whenever the active project changes."""

        if project is None:
            self.project_label.setText("No project selected")
            self._clear_project_data("Select a project on the Worlds page.")
            return

        self.project_label.setText(f"Project: {project.name}")
        self._clear_project_data("Loading project blueprints...")
        self.refresh()

    def _clear_project_data(self, message: str) -> None:
        """Clear all data and selections associated with the previous project."""

        self._clear_blueprints()
        self.plan_id_input.clear()
        self.task_table.setRowCount(0)
        self.output.setPlainText(message)
        self._update_actions()

    def _clear_blueprints(self) -> None:
        self._blueprint_paths.clear()

        for combo in (
            self.blueprint_combo,
            self.old_blueprint_combo,
            self.new_blueprint_combo,
        ):
            combo.blockSignals(True)
            combo.clear()
            combo.blockSignals(False)

    def _clear_task_data(self, message: str) -> None:
        """Remove task rows when a plan cannot be inspected."""

        self.task_table.setRowCount(0)
        self.output.setPlainText(message)
        self._update_actions()

    def refresh(self) -> None:
        project_id = self.selection.project_id
        if project_id is None:
            self._project_changed(None)
            return

        try:
            inspection = self.context.project_service.inspect(project_id)
            if not inspection.get("blueprint_valid", inspection["valid"]):
                raise ValueError(
                    "\n".join(inspection.get("blueprint_errors", inspection["errors"]))
                )

            directory = Path(inspection["blueprint_directory"])
            paths = sorted(
                path.resolve()
                for path in directory.iterdir()
                if path.is_file() and path.suffix.lower() in {".yaml", ".yml"}
            )
        except Exception as exc:
            self._clear_project_data(f"Unable to discover project blueprints:\n\n{exc}")
            self._show_error("Unable to discover project blueprints", exc)
            return

        self._clear_blueprints()

        for path in paths:
            key = str(path)
            self._blueprint_paths[key] = path
            for combo in (
                self.blueprint_combo,
                self.old_blueprint_combo,
                self.new_blueprint_combo,
            ):
                combo.addItem(path.name, key)

        self._update_actions()
        self.output.setPlainText(
            f"Found {len(paths)} blueprint file(s). "
            "Import a plan or inspect a previously imported plan by ID."
        )

    def _selected_path(self, combo: QComboBox) -> Path | None:
        key = combo.currentData()
        return None if key is None else self._blueprint_paths.get(str(key))

    def import_selected(self) -> None:
        path = self._selected_path(self.blueprint_combo)
        project_id = self.selection.project_id
        if path is None or project_id is None:
            return

        try:
            result = self.construction.import_blueprint(
                path,
                project_id=project_id,
            )
            self.plan_id_input.setText(result.plan_id)
            self.inspect_plan(result.plan_id)
            self.output.appendPlainText(
                "\nPlan import summary\n"
                f"Created tasks: {result.tasks_created}\n"
                f"Reused tasks: {result.tasks_reused}\n"
                f"Total tasks: {result.task_count}\n"
                f"Plan ID: {result.plan_id}"
            )
        except Exception as exc:
            self._show_error("Unable to import construction plan", exc)

    def inspect_selected_plan(self) -> None:
        plan_id = self.plan_id_input.text().strip()
        if not plan_id:
            QMessageBox.information(
                self,
                "Plan ID Required",
                "Enter a persistent construction plan ID.",
            )
            return
        self.inspect_plan(plan_id)

    def inspect_plan(self, plan_id: str) -> None:
        try:
            result = self.construction.inspect_plan(plan_id)
            self.task_table.setRowCount(0)

            for task in result.tasks:
                row = self.task_table.rowCount()
                self.task_table.insertRow(row)

                values = (
                    task.step_id,
                    task.name,
                    task.status,
                    task.task_id,
                    task.description,
                )
                for column, value in enumerate(values):
                    item = QTableWidgetItem(str(value))
                    item.setData(Qt.ItemDataRole.UserRole, task.task_id)
                    self.task_table.setItem(row, column, item)

            self.task_table.resizeColumnsToContents()

            artifact_list = self.artifacts.list(plan_id=plan_id)
            artifact_lines = [
                f"{artifact.id} | {artifact.step_id} | {artifact.artifact_type} | {artifact.status}"
                for artifact in artifact_list.artifacts
            ]

            lines = [
                f"Plan ID: {plan_id}",
                f"Blueprint: {result.plan.get('blueprint_name', 'Unknown')}",
                f"Blueprint ID: {result.plan.get('blueprint_id', 'Unknown')}",
                f"Fingerprint: {result.plan.get('blueprint_fingerprint', 'Unknown')}",
                f"Tasks: {result.task_count}",
                f"Artifacts: {artifact_list.artifact_count}",
                "",
                "Artifacts:",
                *(artifact_lines or ["No artifacts registered for this plan."]),
                "",
                "Reconciliation history:",
            ]

            for item in result.reconciliations:
                lines.append(
                    f"{item.get('old_plan_id')} → {item.get('new_plan_id')} "
                    f"({item.get('reconciled_at')})"
                )

            if not result.reconciliations:
                lines.append("No reconciliation history.")

            self.output.setPlainText("\n".join(lines))
            self.plan_id_input.setText(plan_id)
        except Exception as exc:
            self._clear_task_data(f"Unable to inspect construction plan:\n\n{exc}")
            self._show_error("Unable to inspect construction plan", exc)
            return

        self._update_actions()

    def update_selected_task(self) -> None:
        row = self.task_table.currentRow()
        if row < 0:
            return

        item = self.task_table.item(row, 3)
        if item is None:
            return

        task_id = item.data(Qt.ItemDataRole.UserRole)
        status = self.status_combo.currentData()

        try:
            updated = self.context.task_service.set_status(task_id, status)
            self.inspect_plan(self.plan_id_input.text().strip())
            self.output.appendPlainText(f"\nUpdated task {updated.id} to {updated.status}.")
        except Exception as exc:
            self._show_error("Unable to update task status", exc)

    def reconcile_selected(self) -> None:
        old_path = self._selected_path(self.old_blueprint_combo)
        new_path = self._selected_path(self.new_blueprint_combo)
        project_id = self.selection.project_id

        if old_path is None or new_path is None or project_id is None:
            return

        if old_path == new_path:
            QMessageBox.information(
                self,
                "Choose Different Versions",
                "Select two different blueprint files to reconcile.",
            )
            return

        try:
            result = self.construction.reconcile_blueprints(
                old_path,
                new_path,
                project_id=project_id,
            )
            reconciliation = result.reconciliation
            self.plan_id_input.setText(reconciliation.new_plan_id)
            self.inspect_plan(reconciliation.new_plan_id)
            self.output.appendPlainText(
                "\nReconciliation summary\n"
                f"Old plan: {reconciliation.old_plan_id}\n"
                f"New plan: {reconciliation.new_plan_id}\n"
                f"Tasks created: {reconciliation.tasks_created}\n"
                f"Tasks reused: {reconciliation.tasks_reused}\n"
                f"Artifacts reused: {reconciliation.artifacts_reused}\n"
                f"Artifacts marked stale: {reconciliation.artifacts_marked_stale}\n"
                f"Affected steps: {len(reconciliation.affected_step_ids)}\n"
                f"Obsolete steps: {len(reconciliation.obsolete_step_ids)}"
            )
        except Exception as exc:
            self._show_error("Blueprint reconciliation failed", exc)

    def _update_actions(self) -> None:
        has_project = self.selection.project_id is not None
        has_blueprint = self._selected_path(self.blueprint_combo) is not None
        has_task = has_project and self.task_table.currentRow() >= 0

        self.refresh_blueprints_button.setEnabled(has_project)
        self.import_button.setEnabled(has_project and has_blueprint)
        self.reconcile_button.setEnabled(
            has_project
            and self._selected_path(self.old_blueprint_combo) is not None
            and self._selected_path(self.new_blueprint_combo) is not None
        )
        self.inspect_button.setEnabled(has_project and bool(self.plan_id_input.text().strip()))
        self.update_status_button.setEnabled(has_task)

    def _show_error(self, title: str, error: Exception) -> None:
        self.output.setPlainText(f"{title}:\n\n{error}")
        QMessageBox.critical(self, title, str(error))
