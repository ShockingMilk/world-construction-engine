"""Shared accessibility configuration for desktop pages."""

from __future__ import annotations

from PySide6.QtWidgets import (
    QAbstractButton,
    QComboBox,
    QLineEdit,
    QPlainTextEdit,
    QTableWidget,
    QWidget,
)


def _object_name_label(widget: QWidget) -> str:
    """Convert a widget object name into a readable fallback label."""

    object_name = widget.objectName().strip()

    if not object_name:
        return ""

    words = object_name.replace("-", " ").replace("_", " ").strip()
    return words[:1].upper() + words[1:]


def configure_page_accessibility(
    page: QWidget,
    *,
    page_name: str,
    description: str,
    control_names: dict[str, str] | None = None,
    table_names: dict[str, str] | None = None,
) -> None:
    """Assign meaningful accessible names and descriptions to a page."""

    page.setAccessibleName(page_name)
    page.setAccessibleDescription(description)

    for attribute, name in (table_names or {}).items():
        table = getattr(page, attribute, None)
        if isinstance(table, QTableWidget):
            table.setAccessibleName(name)

    for attribute, name in (control_names or {}).items():
        widget = getattr(page, attribute, None)
        if isinstance(widget, QWidget):
            widget.setAccessibleName(name)

    for button in page.findChildren(QAbstractButton):
        if not button.accessibleName():
            name = button.text().replace("&", "").strip()
            if name:
                button.setAccessibleName(name)

        if not button.accessibleDescription() and button.accessibleName():
            button.setAccessibleDescription(f"Activate to {button.accessibleName().lower()}.")

    for field in page.findChildren(QLineEdit):
        if not field.accessibleName():
            name = field.placeholderText().strip() or _object_name_label(field)
            if name:
                field.setAccessibleName(name)

        if not field.accessibleDescription() and field.accessibleName():
            field.setAccessibleDescription(f"Enter or edit {field.accessibleName().lower()}.")

    for combo in page.findChildren(QComboBox):
        if not combo.accessibleName():
            name = _object_name_label(combo)
            if name:
                combo.setAccessibleName(name)

        if not combo.accessibleDescription() and combo.accessibleName():
            combo.setAccessibleDescription(f"Choose a value for {combo.accessibleName().lower()}.")

    for editor in page.findChildren(QPlainTextEdit):
        if not editor.accessibleName():
            name = editor.placeholderText().strip() or _object_name_label(editor)
            editor.setAccessibleName(name or "Details and operation results")

        if not editor.accessibleDescription():
            if editor.isReadOnly():
                editor.setAccessibleDescription(
                    f"Read-only text containing {editor.accessibleName().lower()}."
                )
            else:
                editor.setAccessibleDescription(f"Enter or edit {editor.accessibleName().lower()}.")

    for table in page.findChildren(QTableWidget):
        if not table.accessibleDescription():
            table.setAccessibleDescription(
                "Use the arrow keys to move through the table. "
                "Select a row to enable related actions."
            )

        # Tab moves focus out of the table; arrow keys navigate its cells.
        table.setTabKeyNavigation(False)
