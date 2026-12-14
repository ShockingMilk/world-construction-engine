"""Application services for project and asset management."""

from __future__ import annotations

import hashlib
import mimetypes
import uuid
from pathlib import Path
from typing import Any

from worldengine.artifacts import ArtifactStore
from worldengine.assets.catalog import AssetCatalog
from worldengine.assets.models import AssetRecord
from worldengine.assets.storage import ProjectStorageService
from worldengine.projects.manifest import (
    load_project_manifest,
    write_project_manifest,
)
from worldengine.projects.models import (
    ProjectManifest,
    ProjectMetadata,
    utc_timestamp,
)
from worldengine.projects.store import ProjectStore


class ProjectService:
    """Create, open, inspect, update, and validate WCE projects."""

    def __init__(
        self,
        store: ProjectStore,
        storage: ProjectStorageService,
    ) -> None:
        self.store = store
        self.storage = storage

    def create(
        self,
        project_path: str | Path,
        *,
        name: str,
        description: str = "",
        storage_mode: str = "project",
    ) -> ProjectMetadata:
        """Create a project with its standard directories and registration."""

        if storage_mode not in {"project", "external"}:
            raise ValueError("Storage mode must be 'project' or 'external'.")

        root = Path(project_path).expanduser()

        if root.exists():
            if not root.is_dir():
                raise NotADirectoryError(f"Project path is not a directory: {root}")
            if any(root.iterdir()):
                raise FileExistsError(f"Project directory must be empty before creation: {root}")

        manifest = ProjectManifest(
            project={
                "name": name,
                "description": description,
            },
            assets={"storage_mode": storage_mode},
        )

        # Validate external storage before creating anything in the project.
        # This prevents registration of projects that cannot use their
        # selected asset-storage mode.
        asset_root = self.storage.project_asset_root(root, manifest)

        root_created = False
        asset_root_existed = asset_root.exists()

        try:
            if not root.exists():
                root.mkdir(parents=True, exist_ok=False)
                root_created = True

            root = root.resolve()
            blueprint_root = root / manifest.blueprints.directory

            write_project_manifest(root, manifest, overwrite=False)

            blueprint_root.mkdir(parents=True, exist_ok=True)
            self.storage.ensure_project_asset_root(root, manifest)

            return self.store.register(manifest, root)

        except Exception:
            # Compensate for filesystem changes made during creation.
            (root / "wce-project.yaml").unlink(missing_ok=True)

            if "blueprint_root" in locals():
                try:
                    blueprint_root.rmdir()
                except OSError:
                    pass

            if not asset_root_existed:
                try:
                    asset_root.rmdir()
                except OSError:
                    pass

                # For external storage, the project-specific parent may
                # also have been created by ensure_project_asset_root().
                if storage_mode == "external":
                    try:
                        asset_root.parent.rmdir()
                    except OSError:
                        pass

            if root_created:
                try:
                    root.rmdir()
                except OSError:
                    pass

            raise

    def open(self, project_path: str | Path) -> ProjectMetadata:
        """Validate and register an existing project directory."""

        root = Path(project_path).expanduser().resolve()
        manifest = load_project_manifest(root)
        self._validate_project_directories(root, manifest)
        return self.store.register(manifest, root)

    def get(self, project_id: str) -> ProjectMetadata:
        """Retrieve a registered project."""

        return self.store.get(project_id)

    def list(self) -> list[ProjectMetadata]:
        """List projects registered with this WCE installation."""

        return self.store.list()

    def inspect(self, project_id: str) -> dict[str, Any]:
        """Inspect project structure and asset storage independently."""

        project = self.store.get(project_id)

        if not project.available:
            return {
                "project": project,
                "valid": False,
                "errors": ["Registered project directory is unavailable."],
                "blueprint_valid": False,
                "blueprint_errors": ["Registered project directory is unavailable."],
                "asset_storage_valid": False,
                "asset_storage_errors": [],
                "blueprint_directory": None,
                "asset_directory": None,
                "manifest": None,
            }

        root = Path(project.project_path)
        manifest = load_project_manifest(root)

        blueprint_errors = self._validate_project_directories(root, manifest)
        asset_errors: list[str] = []
        asset_root: Path | None = None

        try:
            asset_root = self.storage.project_asset_root(root, manifest)
        except (OSError, ValueError) as exc:
            asset_errors.append(str(exc))

        errors = [*blueprint_errors, *asset_errors]

        return {
            "project": project,
            "valid": not errors,
            "errors": errors,
            "blueprint_valid": not blueprint_errors,
            "blueprint_errors": blueprint_errors,
            "asset_storage_valid": not asset_errors,
            "asset_storage_errors": asset_errors,
            "blueprint_directory": str(root / manifest.blueprints.directory),
            "asset_directory": None if asset_root is None else str(asset_root),
            "manifest": manifest,
        }

    def update(
        self,
        project_id: str,
        *,
        name: str | None = None,
        description: str | None = None,
        storage_mode: str | None = None,
    ) -> ProjectMetadata:
        """Update project manifest metadata without changing its identity.

        The manifest is restored if the subsequent registry update fails.
        The filesystem and SQLite registry cannot participate in one atomic
        transaction, so this is compensating rollback rather than global
        cross-resource atomicity.
        """

        current = self.store.get(project_id)

        if not current.available:
            raise FileNotFoundError(f"Project directory is unavailable: {current.project_path}")

        root = Path(current.project_path)
        manifest = load_project_manifest(root)

        if storage_mode is not None and storage_mode not in {"project", "external"}:
            raise ValueError("Storage mode must be 'project' or 'external'.")

        updated_project = manifest.project.model_copy(
            update={
                "name": manifest.project.name if name is None else name,
                "description": (
                    manifest.project.description if description is None else description
                ),
                "updated_at": utc_timestamp(),
            }
        )

        updated_assets = manifest.assets.model_copy(
            update={
                "storage_mode": (
                    manifest.assets.storage_mode if storage_mode is None else storage_mode
                )
            }
        )

        updated_manifest = manifest.model_copy(
            update={
                "project": updated_project,
                "assets": updated_assets,
            }
        )

        updated_manifest = ProjectManifest.model_validate(
            updated_manifest.model_dump(mode="python")
        )

        write_project_manifest(root, updated_manifest)

        try:
            return self.store.register(updated_manifest, root)
        except Exception as registration_error:
            try:
                write_project_manifest(root, manifest)
            except Exception as rollback_error:
                raise RuntimeError(
                    "Project registry update failed and the original manifest "
                    "could not be restored. Manual reconciliation is required."
                ) from rollback_error

            raise registration_error

    def validate(self, project_id: str) -> dict[str, Any]:
        """Validate the project manifest and referenced project directories."""

        return self.inspect(project_id)

    def remove_registration(self, project_id: str) -> None:
        """Remove a local registration without deleting project files."""

        self.store.remove(project_id)

    @staticmethod
    def _validate_project_directories(
        root: Path,
        manifest: ProjectManifest,
    ) -> list[str]:
        errors: list[str] = []

        blueprint_root = (root / manifest.blueprints.directory).resolve()

        try:
            blueprint_root.relative_to(root.resolve())
        except ValueError:
            errors.append("Blueprint directory escapes the project root.")
            return errors

        if blueprint_root.exists() and not blueprint_root.is_dir():
            errors.append("Configured blueprint path is not a directory.")

        return errors


class AssetService:
    """Manage user-facing project assets independently of artifact provenance."""

    def __init__(
        self,
        catalog: AssetCatalog,
        storage: ProjectStorageService,
        projects: ProjectStore,
        artifacts: ArtifactStore,
    ) -> None:
        self.catalog = catalog
        self.storage = storage
        self.projects = projects
        self.artifacts = artifacts

    def import_file(
        self,
        project_id: str,
        source_path: str | Path,
        *,
        name: str | None = None,
        description: str = "",
        category: str = "imported",
        tags: list[str] | None = None,
        metadata: dict[str, Any] | None = None,
        artifact_id: str | None = None,
    ) -> AssetRecord:
        """Copy a file into managed storage and register its metadata."""

        project = self.projects.get(project_id)

        if not project.available:
            raise FileNotFoundError(f"Project directory is unavailable: {project.project_path}")

        root = Path(project.project_path)
        manifest = load_project_manifest(root)

        if artifact_id is not None:
            self.artifacts.get_artifact(artifact_id)

        relative_path, destination, digest, size = self.storage.import_file(
            source_path,
            root,
            manifest,
            category=category,
            display_name=name,
        )

        try:
            media_type, _ = mimetypes.guess_type(destination.name)

            return self.catalog.add(
                project_id=project_id,
                name=name or Path(source_path).name,
                description=description,
                category=category,
                storage_mode=manifest.assets.storage_mode,
                relative_path=relative_path,
                media_type=media_type,
                size_bytes=size,
                sha256=digest,
                tags=tags,
                metadata=metadata,
                artifact_id=artifact_id,
            )
        except Exception:
            self.storage.delete_managed_file(
                root,
                manifest,
                relative_path,
            )
            raise

    def get(self, asset_id: str) -> AssetRecord:
        """Retrieve an asset and calculate its actual availability."""

        record = self.catalog.get(asset_id)
        return self._with_availability(record)

    def list(
        self,
        project_id: str,
        *,
        category: str | None = None,
        tag: str | None = None,
        query: str | None = None,
    ) -> list[AssetRecord]:
        """Search the asset catalog within one project."""

        project = self.projects.get(project_id)

        if not project.available:
            return self.catalog.list(
                project_id=project_id,
                category=category,
                tag=tag,
                query=query,
                available=False,
            )

        records = self.catalog.list(
            project_id=project_id,
            category=category,
            tag=tag,
            query=query,
        )
        return [self._with_availability(record) for record in records]

    def update_metadata(
        self,
        asset_id: str,
        *,
        name: str | None = None,
        description: str | None = None,
        category: str | None = None,
        tags: list[str] | None = None,
        metadata: dict[str, Any] | None = None,
        artifact_id: str | None = None,
    ) -> AssetRecord:
        """Update descriptive fields without changing the stored file."""

        if artifact_id is not None:
            self.artifacts.get_artifact(artifact_id)

        self.catalog.update_metadata(
            asset_id,
            name=name,
            description=description,
            category=category,
            tags=tags,
            metadata=metadata,
            artifact_id=artifact_id,
        )
        return self.get(asset_id)

    def link_artifact(self, asset_id: str, artifact_id: str) -> AssetRecord:
        """Link a catalog asset to an existing construction artifact."""

        self.artifacts.get_artifact(artifact_id)
        self.catalog.update_metadata(asset_id, artifact_id=artifact_id)
        return self.get(asset_id)

    def verify(self, asset_id: str) -> dict[str, Any]:
        """Verify a managed asset's existence, size, and SHA-256 digest."""

        record = self.catalog.get(asset_id)
        project = self.projects.get(record.project_id)

        if not project.available:
            return {
                "asset_id": asset_id,
                "available": False,
                "valid": False,
                "error": "Project directory is unavailable.",
            }

        root = Path(project.project_path)
        manifest = load_project_manifest(root)

        try:
            path = self.storage.resolve_asset(
                root,
                manifest,
                record.relative_path,
            )
        except (OSError, ValueError) as exc:
            return {
                "asset_id": asset_id,
                "available": False,
                "valid": False,
                "error": str(exc),
            }

        if not path.is_file():
            return {
                "asset_id": asset_id,
                "available": False,
                "valid": False,
                "error": "Asset file is missing.",
            }

        digest = hashlib.sha256()

        with path.open("rb") as file:
            while chunk := file.read(1024 * 1024):
                digest.update(chunk)

        actual_hash = digest.hexdigest()
        actual_size = path.stat().st_size

        return {
            "asset_id": asset_id,
            "available": True,
            "valid": (actual_hash == record.sha256 and actual_size == record.size_bytes),
            "expected_sha256": record.sha256,
            "actual_sha256": actual_hash,
            "expected_size": record.size_bytes,
            "actual_size": actual_size,
        }

    def remove(
        self,
        asset_id: str,
        *,
        delete_file: bool = False,
    ) -> None:
        """Remove a catalog entry, optionally deleting its managed file.

        When deleting the managed file, first rename it to a unique
        same-directory tombstone. If catalog removal fails, restore the
        original filename. After catalog removal succeeds, unlink the
        tombstone. A failed final unlink leaves an orphan tombstone rather
        than a catalog row pointing at a missing file.
        """

        record = self.catalog.get(asset_id)
        tombstone: Path | None = None
        original_path: Path | None = None

        if delete_file:
            project = self.projects.get(record.project_id)

            if not project.available:
                raise FileNotFoundError(f"Project directory is unavailable: {project.project_path}")

            root = Path(project.project_path)
            manifest = load_project_manifest(root)
            original_path = self.storage.resolve_asset(
                root,
                manifest,
                record.relative_path,
            )

            if original_path.exists():
                if not original_path.is_file():
                    raise IsADirectoryError(f"Asset path is not a file: {original_path}")

                tombstone = original_path.with_name(
                    f".{original_path.name}.{uuid.uuid4().hex}.deleting"
                )
                original_path.rename(tombstone)

        try:
            self.catalog.remove_record(asset_id)
        except Exception:
            if tombstone is not None and original_path is not None:
                try:
                    if not original_path.exists():
                        tombstone.rename(original_path)
                except OSError as rollback_error:
                    raise RuntimeError(
                        "Asset catalog removal failed and the managed file "
                        "could not be restored from its deletion tombstone."
                    ) from rollback_error
            raise

        if tombstone is not None:
            try:
                tombstone.unlink(missing_ok=True)
            except OSError:
                # The catalog entry is already gone. Leave the tombstone
                # for later cleanup rather than reporting a failed removal.
                pass

    def _with_availability(self, record: AssetRecord) -> AssetRecord:
        """Return an asset record with filesystem availability checked."""

        project = self.projects.get(record.project_id)

        if not project.available:
            return record.model_copy(update={"available": False})

        manifest = load_project_manifest(project.project_path)

        try:
            path = self.storage.resolve_asset(
                project.project_path,
                manifest,
                record.relative_path,
            )
            available = path.is_file()
        except (OSError, ValueError):
            available = False

        return record.model_copy(update={"available": available})
