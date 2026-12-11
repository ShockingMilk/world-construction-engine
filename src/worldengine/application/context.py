"""Application context and dependency composition."""

from __future__ import annotations

from worldengine.application.project_services import AssetService, ProjectService
from worldengine.application.project_transfer import ProjectTransferService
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
from worldengine.assets.catalog import AssetCatalog
from worldengine.assets.storage import ProjectStorageService
from worldengine.config import Settings
from worldengine.construction import ConstructionManager
from worldengine.projects.store import ProjectStore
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
        self._project_store: ProjectStore | None = None
        self._asset_catalog: AssetCatalog | None = None
        self._project_storage: ProjectStorageService | None = None

        self._workspace_service: WorkspaceService | None = None
        self._blueprint_service: BlueprintService | None = None
        self._planning_service: PlanningService | None = None
        self._task_service: TaskService | None = None
        self._construction_service: ConstructionService | None = None
        self._artifact_service: ArtifactService | None = None
        self._registry_service: RegistryService | None = None
        self._project_service: ProjectService | None = None
        self._asset_service: AssetService | None = None
        self._project_transfer_service: ProjectTransferService | None = None

    @property
    def database_path(self):
        """Return the shared operational SQLite database path."""

        return self.storage_layout.state_root / "tasks.sqlite3"

    @property
    def task_store(self) -> TaskStore:
        """Return the shared task store, initializing internal storage."""

        if self._task_store is None:
            self.storage_layout.ensure_internal_layout()
            self._task_store = TaskStore(self.database_path)

        return self._task_store

    @property
    def artifact_store(self) -> ArtifactStore:
        """Return the artifact store using the shared SQLite database."""

        if self._artifact_store is None:
            self.storage_layout.ensure_internal_layout()
            self._artifact_store = ArtifactStore(self.database_path)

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
    def project_store(self) -> ProjectStore:
        """Return the engine-local project registration index."""

        if self._project_store is None:
            self.storage_layout.ensure_internal_layout()
            self._project_store = ProjectStore(self.database_path)

        return self._project_store

    @property
    def asset_catalog(self) -> AssetCatalog:
        """Return the engine-local asset metadata catalog."""

        if self._asset_catalog is None:
            self.storage_layout.ensure_internal_layout()
            self._asset_catalog = AssetCatalog(self.database_path)

        return self._asset_catalog

    @property
    def project_storage(self) -> ProjectStorageService:
        """Return project-local and externally managed asset storage."""

        if self._project_storage is None:
            self._project_storage = ProjectStorageService(self.settings.external_storage_root)

        return self._project_storage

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

    @property
    def project_service(self) -> ProjectService:
        if self._project_service is None:
            self._project_service = ProjectService(
                self.project_store,
                self.project_storage,
            )

        return self._project_service

    @property
    def asset_service(self) -> AssetService:
        if self._asset_service is None:
            self._asset_service = AssetService(
                self.asset_catalog,
                self.project_storage,
                self.project_store,
                self.artifact_store,
            )

        return self._asset_service

    @property
    def project_transfer_service(self) -> ProjectTransferService:
        """Return the portable project transfer service."""

        if self._project_transfer_service is None:
            self._project_transfer_service = ProjectTransferService(
                self.project_store,
                self.asset_catalog,
                self.project_storage,
            )

        return self._project_transfer_service


def create_application_context(settings: Settings) -> ApplicationContext:
    """Create an application context for the supplied runtime settings."""

    return ApplicationContext(settings)
