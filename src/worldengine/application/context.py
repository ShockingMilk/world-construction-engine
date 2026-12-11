"""Application context and dependency composition."""

from __future__ import annotations

from worldengine.application.services import (
    ArtifactService,
    BlueprintService,
    ConstructionService,
    PlanningService,
    RegistryService,
    TaskService,
    WorkspaceService,
)
from worldengine.artifacts import ArtifactStore
from worldengine.config import Settings
from worldengine.construction import ConstructionManager
from worldengine.storage import StorageLayout
from worldengine.tasks import TaskStore


class ApplicationContext:
    """Provide a shared set of application services.

    The context owns dependency composition, not domain behavior.

    Database-backed components are initialized lazily. Read-only operations
    such as blueprint validation and planning therefore do not create a
    workspace database as a side effect.
    """

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.storage_layout = StorageLayout.from_settings(settings)

        self._task_store: TaskStore | None = None
        self._artifact_store: ArtifactStore | None = None
        self._construction_manager: ConstructionManager | None = None

        self._workspace_service: WorkspaceService | None = None
        self._blueprint_service: BlueprintService | None = None
        self._planning_service: PlanningService | None = None
        self._task_service: TaskService | None = None
        self._construction_service: ConstructionService | None = None
        self._artifact_service: ArtifactService | None = None
        self._registry_service: RegistryService | None = None

    @property
    def task_store(self) -> TaskStore:
        """Return the shared task store, initializing internal storage."""

        if self._task_store is None:
            self.storage_layout.ensure_internal_layout()
            self._task_store = TaskStore(self.storage_layout.state_root / "tasks.sqlite3")

        return self._task_store

    @property
    def artifact_store(self) -> ArtifactStore:
        """Return the artifact store using the shared SQLite database."""

        if self._artifact_store is None:
            self._artifact_store = ArtifactStore(self.storage_layout.state_root / "tasks.sqlite3")

        return self._artifact_store

    @property
    def construction_manager(self) -> ConstructionManager:
        """Return the construction manager using shared stores."""

        if self._construction_manager is None:
            self._construction_manager = ConstructionManager(
                self.task_store,
                artifact_store=self.artifact_store,
            )

        return self._construction_manager

    @property
    def workspace_service(self) -> WorkspaceService:
        if self._workspace_service is None:
            self._workspace_service = WorkspaceService(
                self.storage_layout,
                task_store_factory=lambda: self.task_store,
            )

        return self._workspace_service

    @property
    def blueprint_service(self) -> BlueprintService:
        if self._blueprint_service is None:
            self._blueprint_service = BlueprintService()

        return self._blueprint_service

    @property
    def planning_service(self) -> PlanningService:
        if self._planning_service is None:
            self._planning_service = PlanningService(self.blueprint_service)

        return self._planning_service

    @property
    def task_service(self) -> TaskService:
        if self._task_service is None:
            self._task_service = TaskService(self.task_store)

        return self._task_service

    @property
    def construction_service(self) -> ConstructionService:
        if self._construction_service is None:
            self._construction_service = ConstructionService(
                manager=self.construction_manager,
                blueprint_service=self.blueprint_service,
                planning_service=self.planning_service,
                task_store=self.task_store,
            )

        return self._construction_service

    @property
    def artifact_service(self) -> ArtifactService:
        if self._artifact_service is None:
            self._artifact_service = ArtifactService(self.artifact_store)

        return self._artifact_service

    @property
    def registry_service(self) -> RegistryService:
        if self._registry_service is None:
            self._registry_service = RegistryService(self.settings.registry_dir)

        return self._registry_service


def create_application_context(settings: Settings) -> ApplicationContext:
    """Create an application context for the supplied runtime settings."""

    return ApplicationContext(settings)
