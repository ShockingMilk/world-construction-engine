"""Shared presentation state for desktop project workflows."""

from __future__ import annotations

from PySide6.QtCore import QObject, Signal

from worldengine.application.contracts import ProjectMetadataContract


class ProjectSelection(QObject):
    """Track the active project and notify interested pages."""

    changed = Signal(object)

    def __init__(self) -> None:
        super().__init__()
        self._project: ProjectMetadataContract | None = None

    @property
    def project(self) -> ProjectMetadataContract | None:
        return self._project

    @property
    def project_id(self) -> str | None:
        return None if self._project is None else self._project.project_id

    def select(self, project: ProjectMetadataContract | None) -> None:
        self._project = project
        self.changed.emit(project)
