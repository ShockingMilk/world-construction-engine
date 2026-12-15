"""Project-scoped asset library desktop workflow."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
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

from worldengine.application import ApplicationContext, AssetContractAdapter
from worldengine.gui.state import ProjectSelection


class AssetMetadataDialog(QDialog):
    """Collect descriptive metadata for an asset."""

    def __init__(
        self,
        parent: QWidget | None = None,
        *,
        name: str = "",
        description: str = "",
        category: str = "imported",
        tags: str = "",
        metadata: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle("Asset Metadata")
        self.setMinimumWidth(520)

        layout = QFormLayout(self)

        self.name_input = QLineEdit(name)
        self.description_input = QPlainTextEdit(description)
        self.description_input.setMaximumHeight(85)
        self.category_input = QLineEdit(category)
        self.tags_input = QLineEdit(tags)
        self.tags_input.setPlaceholderText("Comma-separated tags")

        self.metadata_input = QPlainTextEdit(
            json.dumps(metadata or {}, indent=2, ensure_ascii=False)
        )
        self.metadata_input.setPlaceholderText("JSON object")
        self.metadata_input.setMinimumHeight(130)

        layout.addRow("Name *", self.name_input)
        layout.addRow("Description", self.description_input)
        layout.addRow("Category *", self.category_input)
        layout.addRow("Tags", self.tags_input)
        layout.addRow("Metadata JSON", self.metadata_input)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self._accept)
        buttons.rejected.connect(self.reject)
        layout.addRow(buttons)

    def values(self) -> dict[str, Any]:
        """Return validated metadata values."""

        name = self.name_input.text().strip()
        category = self.category_input.text().strip()

        if not name:
            raise ValueError("Asset name is required.")
        if not category:
            raise ValueError("Asset category is required.")

        try:
            metadata = json.loads(self.metadata_input.toPlainText() or "{}")
        except json.JSONDecodeError as exc:
            raise ValueError(f"Metadata must contain valid JSON: {exc}") from exc

        if not isinstance(metadata, dict):
            raise ValueError("Metadata must be a JSON object.")

        tags = [item.strip() for item in self.tags_input.text().split(",") if item.strip()]

        return {
            "name": name,
            "description": self.description_input.toPlainText().strip(),
            "category": category,
            "tags": tags,
            "metadata": metadata,
        }

    def _accept(self) -> None:
        try:
            self.values()
        except ValueError as exc:
            QMessageBox.warning(self, "Invalid Asset Metadata", str(exc))
            return
        self.accept()


class AssetLibraryPage(QWidget):
    """Browse, import, edit, verify, and remove project assets."""

    def __init__(
        self,
        context: ApplicationContext,
        selection: ProjectSelection,
    ) -> None:
        super().__init__()
        self.context = context
        self.selection = selection
        self._adapter: AssetContractAdapter | None = None

        layout = QVBoxLayout(self)

        toolbar = QHBoxLayout()
        self.project_label = QLabel("No project selected")
        self.query_input = QLineEdit()
        self.query_input.setPlaceholderText("Search assets")
        self.category_input = QLineEdit()
        self.category_input.setPlaceholderText("Category filter")
        self.tag_input = QLineEdit()
        self.tag_input.setPlaceholderText("Tag filter")

        self.refresh_button = QPushButton("Refresh")
        self.import_button = QPushButton("Import File…")
        self.edit_button = QPushButton("Edit Metadata")
        self.verify_button = QPushButton("Verify Integrity")
        self.remove_button = QPushButton("Remove Asset")

        toolbar.addWidget(self.project_label, 1)
        toolbar.addWidget(self.query_input)
        toolbar.addWidget(self.category_input)
        toolbar.addWidget(self.tag_input)
        toolbar.addWidget(self.refresh_button)
        layout.addLayout(toolbar)

        actions = QHBoxLayout()
        for button in (
            self.import_button,
            self.edit_button,
            self.verify_button,
            self.remove_button,
        ):
            actions.addWidget(button)
        layout.addLayout(actions)

        self.table = QTableWidget(0, 6)
        self.table.setHorizontalHeaderLabels(
            ["Name", "Category", "Size", "Storage", "Available", "SHA-256"]
        )
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.horizontalHeader().setStretchLastSection(True)
        layout.addWidget(self.table, 1)

        self.details = QPlainTextEdit()
        self.details.setReadOnly(True)
        self.details.setPlaceholderText(
            "Select an asset to inspect its metadata and operation results."
        )
        self.details.setMaximumHeight(150)
        layout.addWidget(self.details)

        self.refresh_button.clicked.connect(self.refresh)
        self.import_button.clicked.connect(self.choose_import)
        self.edit_button.clicked.connect(self.edit_selected)
        self.verify_button.clicked.connect(self.verify_selected)
        self.remove_button.clicked.connect(self.remove_selected)
        self.query_input.returnPressed.connect(self.refresh)
        self.category_input.returnPressed.connect(self.refresh)
        self.tag_input.returnPressed.connect(self.refresh)
        self.table.itemSelectionChanged.connect(self._show_selected)
        self.selection.changed.connect(self._project_changed)

        self._update_actions()

    def _clear_assets(self, message: str) -> None:
        """Clear asset rows and invalidate any previous selection."""

        self.table.setRowCount(0)
        self.details.setPlainText(message)
        self._update_actions()

    @property
    def adapter(self) -> AssetContractAdapter:
        """Initialize the asset service only when first needed."""

        if self._adapter is None:
            self._adapter = AssetContractAdapter(self.context.asset_service)
        return self._adapter

    def _project_changed(self, project: object) -> None:
        if project is None:
            self.project_label.setText("No project selected")
            self._clear_assets("Select a project on the Worlds page.")
            return

        self.project_label.setText(f"Project: {project.name}")
        self._clear_assets("Loading project assets...")
        self.refresh()

    def _selected_asset_id(self) -> str | None:
        row = self.table.currentRow()
        if row < 0:
            return None
        item = self.table.item(row, 0)
        if item is None:
            return None
        return item.data(Qt.ItemDataRole.UserRole)

    def _update_actions(self) -> None:
        has_project = self.selection.project_id is not None
        has_asset = self._selected_asset_id() is not None

        self.refresh_button.setEnabled(has_project)
        self.import_button.setEnabled(has_project)
        self.edit_button.setEnabled(has_asset)
        self.verify_button.setEnabled(has_asset)
        self.remove_button.setEnabled(has_asset)

    def refresh(self) -> None:
        project_id = self.selection.project_id
        if project_id is None:
            self._project_changed(None)
            return

        try:
            result = self.adapter.list(
                project_id,
                query=self.query_input.text().strip() or None,
                category=self.category_input.text().strip() or None,
                tag=self.tag_input.text().strip() or None,
            )
        except Exception as exc:
            self._clear_assets(f"Unable to list project assets:\n\n{exc}")
            self._show_error("Unable to list project assets", exc)
            return

        self.table.setRowCount(0)

        for asset in result.assets:
            row = self.table.rowCount()
            self.table.insertRow(row)

            values = (
                asset.name,
                asset.category,
                f"{asset.size_bytes:,} bytes",
                asset.storage_mode,
                "Yes" if asset.available else "No",
                asset.sha256[:16] + "…",
            )

            for column, value in enumerate(values):
                item = QTableWidgetItem(str(value))
                item.setData(Qt.ItemDataRole.UserRole, asset.id)
                self.table.setItem(row, column, item)

        self.table.resizeColumnsToContents()
        self.details.setPlainText(f"{result.asset_count} asset(s) found for this project.")
        self._update_actions()

    def choose_import(self) -> None:
        selected, _ = QFileDialog.getOpenFileName(
            self,
            "Import Asset",
            "",
            "All files (*)",
        )
        if not selected:
            return

        source = Path(selected)
        dialog = AssetMetadataDialog(self, name=source.name)

        if dialog.exec() != QDialog.DialogCode.Accepted:
            return

        try:
            values = dialog.values()
            self.import_file(source, **values)
        except Exception as exc:
            self._show_error("Unable to import asset", exc)

    def import_file(
        self,
        source_path: str | Path,
        *,
        name: str,
        description: str = "",
        category: str = "imported",
        tags: list[str] | None = None,
        metadata: dict[str, Any] | None = None,
    ):
        """Import a file through the existing transactional asset service."""

        project_id = self.selection.project_id
        if project_id is None:
            raise ValueError("Select a project before importing assets.")

        asset = self.adapter.import_file(
            project_id,
            source_path,
            name=name,
            description=description,
            category=category,
            tags=tags,
            metadata=metadata,
        )
        self.refresh()
        self.details.setPlainText(
            f"Asset imported successfully.\n\n"
            f"Name: {asset.name}\n"
            f"ID: {asset.id}\n"
            f"Path: {asset.relative_path}\n"
            f"SHA-256: {asset.sha256}"
        )
        return asset

    def edit_selected(self) -> None:
        asset_id = self._selected_asset_id()
        if asset_id is None:
            return

        try:
            asset = self.adapter.get(asset_id)
            dialog = AssetMetadataDialog(
                self,
                name=asset.name,
                description=asset.description,
                category=asset.category,
                tags=", ".join(asset.tags),
                metadata=asset.metadata,
            )

            if dialog.exec() != QDialog.DialogCode.Accepted:
                return

            updated = self.adapter.update_metadata(
                asset_id,
                **dialog.values(),
            )
            self.refresh()
            self.details.setPlainText(
                f"Metadata updated for {updated.name}.\nAsset ID: {updated.id}"
            )
        except Exception as exc:
            self._show_error("Unable to update asset metadata", exc)

    def verify_selected(self) -> None:
        asset_id = self._selected_asset_id()
        if asset_id is None:
            return

        try:
            result = self.adapter.verify(asset_id)
        except Exception as exc:
            self._show_error("Asset verification failed", exc)
            return

        lines = [
            f"Asset ID: {result.asset_id}",
            f"Available: {'Yes' if result.available else 'No'}",
            f"Integrity valid: {'Yes' if result.valid else 'No'}",
        ]

        if result.expected_sha256:
            lines.extend(
                [
                    f"Expected SHA-256: {result.expected_sha256}",
                    f"Actual SHA-256: {result.actual_sha256}",
                    f"Expected size: {result.expected_size}",
                    f"Actual size: {result.actual_size}",
                ]
            )

        if result.error:
            lines.append(f"Error: {result.error}")

        self.details.setPlainText("\n".join(lines))
        self.refresh()

    def remove_selected(self) -> None:
        asset_id = self._selected_asset_id()
        if asset_id is None:
            return

        choice = QMessageBox(self)
        choice.setWindowTitle("Remove Asset")
        choice.setText(
            "Choose how to remove this asset.\n\n"
            "Removing the catalog record does not delete the managed file "
            "unless you explicitly choose that option."
        )
        catalog_only = choice.addButton(
            "Remove Catalog Record Only",
            QMessageBox.ButtonRole.AcceptRole,
        )
        delete_file = choice.addButton(
            "Delete Record and Managed File",
            QMessageBox.ButtonRole.DestructiveRole,
        )
        choice.addButton(QMessageBox.StandardButton.Cancel)
        choice.exec()

        selected = choice.clickedButton()
        if selected not in (catalog_only, delete_file):
            return

        try:
            self.adapter.remove(
                asset_id,
                delete_file=(selected is delete_file),
            )
            self.refresh()
            self.details.setPlainText("Asset removal completed.")
        except Exception as exc:
            self._show_error("Unable to remove asset", exc)

    def _show_selected(self) -> None:
        asset_id = self._selected_asset_id()
        self._update_actions()

        if asset_id is None:
            return

        try:
            asset = self.adapter.get(asset_id)
        except Exception as exc:
            self._show_error("Unable to retrieve asset", exc)
            return

        self.details.setPlainText(
            f"Name: {asset.name}\n"
            f"ID: {asset.id}\n"
            f"Description: {asset.description}\n"
            f"Category: {asset.category}\n"
            f"Storage: {asset.storage_mode}\n"
            f"Relative path: {asset.relative_path}\n"
            f"Size: {asset.size_bytes:,} bytes\n"
            f"Available: {'Yes' if asset.available else 'No'}\n"
            f"Tags: {', '.join(asset.tags)}\n"
            f"Metadata: {json.dumps(asset.metadata, indent=2)}"
        )

    def _show_error(self, title: str, error: Exception) -> None:
        QMessageBox.critical(self, title, str(error))
