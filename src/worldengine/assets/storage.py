"""Safe project-local and externally managed asset storage."""

from __future__ import annotations

import hashlib
import os
from pathlib import Path, PurePosixPath, PureWindowsPath
from uuid import uuid4

from worldengine.projects.models import ProjectManifest


class ProjectStorageService:
    """Resolve and manage project asset files."""

    def __init__(self, external_storage_root: str | Path | None = None) -> None:
        self.external_storage_root = (
            None
            if external_storage_root is None
            else Path(external_storage_root).expanduser().resolve()
        )

    @staticmethod
    def _safe_relative_path(value: str | Path) -> Path:
        text = str(value).replace("\\", "/")
        posix = PurePosixPath(text)
        windows = PureWindowsPath(str(value))

        if (
            not text.strip()
            or posix.is_absolute()
            or windows.is_absolute()
            or windows.drive
            or ".." in posix.parts
            or ".." in windows.parts
        ):
            raise ValueError("Asset path must be a safe relative path.")

        return Path(*posix.parts)

    def project_asset_root(
        self,
        project_path: str | Path,
        manifest: ProjectManifest,
    ) -> Path:
        """Resolve the selected project's asset root."""

        project_root = Path(project_path).expanduser().resolve()

        if manifest.assets.storage_mode == "project":
            base = project_root
        else:
            if self.external_storage_root is None:
                raise ValueError(
                    "This project uses external asset storage, but no external "
                    "storage root is configured."
                )

            base = self.external_storage_root

            if not base.exists():
                raise FileNotFoundError(f"Configured external storage is unavailable: {base}")

            if not base.is_dir():
                raise NotADirectoryError(f"External storage root is not a directory: {base}")

            base = base / "projects" / manifest.project.id

        relative = self._safe_relative_path(manifest.assets.directory)
        root = (base / relative).resolve()

        try:
            root.relative_to(base.resolve())
        except ValueError as exc:
            raise ValueError("Project asset directory escapes its storage root.") from exc

        return root

    def ensure_project_asset_root(
        self,
        project_path: str | Path,
        manifest: ProjectManifest,
    ) -> Path:
        """Create the asset root after validating its storage configuration."""

        root = self.project_asset_root(project_path, manifest)
        root.mkdir(parents=True, exist_ok=True)
        return root

    def resolve_asset(
        self,
        project_path: str | Path,
        manifest: ProjectManifest,
        relative_path: str | Path,
    ) -> Path:
        """Resolve a catalog path while rejecting traversal and symlink escapes."""

        root = self.project_asset_root(project_path, manifest).resolve()
        relative = self._safe_relative_path(relative_path)
        candidate = (root / relative).resolve()

        try:
            candidate.relative_to(root)
        except ValueError as exc:
            raise ValueError("Asset path escapes the configured project storage root.") from exc

        return candidate

    def import_file(
        self,
        source_path: str | Path,
        project_path: str | Path,
        manifest: ProjectManifest,
        *,
        category: str = "imported",
        display_name: str | None = None,
    ) -> tuple[Path, str, int]:
        """Copy a source file into managed storage and return path, hash, and size."""

        source = Path(source_path).expanduser().resolve()

        if not source.is_file():
            raise FileNotFoundError(f"Asset source file does not exist: {source}")

        if source.is_symlink():
            raise ValueError("Symbolic links cannot be imported as asset files.")

        if not category or any(char in category for char in ("/", "\\", "..")):
            raise ValueError("Asset category must be a simple directory name.")

        root = self.ensure_project_asset_root(project_path, manifest)
        category_root = (root / category).resolve()

        try:
            category_root.relative_to(root.resolve())
        except ValueError as exc:
            raise ValueError("Asset category escapes project storage.") from exc

        category_root.mkdir(parents=True, exist_ok=True)

        name = display_name or source.name
        safe_name = Path(name).name.strip()

        if not safe_name or safe_name in {".", ".."}:
            raise ValueError("Asset display name is invalid.")

        destination_name = f"{uuid4().hex}_{safe_name}"
        destination = category_root / destination_name

        digest = hashlib.sha256()
        size = 0

        temporary = destination.with_name(f".{destination.name}.tmp")

        try:
            with source.open("rb") as source_file, temporary.open("xb") as target_file:
                while chunk := source_file.read(1024 * 1024):
                    digest.update(chunk)
                    size += len(chunk)
                    target_file.write(chunk)

                target_file.flush()
                os.fsync(target_file.fileno())

            temporary.replace(destination)
        except Exception:
            temporary.unlink(missing_ok=True)
            raise

        relative_path = destination.relative_to(root).as_posix()
        return relative_path, destination, digest.hexdigest(), size

    def delete_managed_file(
        self,
        project_path: str | Path,
        manifest: ProjectManifest,
        relative_path: str,
    ) -> None:
        """Delete a managed file only when it resolves inside the asset root."""

        path = self.resolve_asset(project_path, manifest, relative_path)

        if path.exists():
            if not path.is_file():
                raise IsADirectoryError(f"Asset path is not a file: {path}")
            path.unlink()
