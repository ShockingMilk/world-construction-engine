"""Portable WCE project import and export."""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import stat
import tempfile
import zipfile
from pathlib import Path, PurePosixPath
from typing import Any
import yaml

from worldengine.assets.catalog import AssetCatalog
from worldengine.assets.storage import ProjectStorageService
from worldengine.projects.manifest import (
    PROJECT_MANIFEST_FILENAME,
    load_project_manifest,
    write_project_manifest,
)
from worldengine.projects.models import ProjectManifest
from worldengine.projects.store import ProjectStore

TRANSFER_FORMAT_VERSION = 1
TRANSFER_INDEX_FILENAME = "wce-transfer.json"
MAX_ARCHIVE_FILES = 100_000
MAX_ARCHIVE_SIZE = 20 * 1024 * 1024 * 1024


class ProjectTransferService:
    """Export and import portable WCE project archives."""

    def __init__(
        self,
        projects: ProjectStore,
        catalog: AssetCatalog,
        storage: ProjectStorageService,
    ) -> None:
        self.projects = projects
        self.catalog = catalog
        self.storage = storage

    def export_project(
        self,
        project_id: str,
        archive_path: str | Path,
    ) -> Path:
        """Export a project and its managed assets to a ZIP archive."""

        project = self.projects.get(project_id)

        if not project.available:
            raise FileNotFoundError(f"Project directory is unavailable: {project.project_path}")

        root = Path(project.project_path)
        manifest = load_project_manifest(root)
        records = self.catalog.export_project_records(project_id)

        destination = Path(archive_path).expanduser().resolve()
        destination.parent.mkdir(parents=True, exist_ok=True)

        if destination.exists():
            raise FileExistsError(f"Export destination already exists: {destination}")

        index = {
            "format_version": TRANSFER_FORMAT_VERSION,
            "project_id": project_id,
            "assets": records,
        }

        temporary = destination.with_name(f".{destination.name}.{os.getpid()}.tmp")

        try:
            with zipfile.ZipFile(
                temporary,
                "w",
                compression=zipfile.ZIP_DEFLATED,
                compresslevel=6,
            ) as archive:
                archive.write(
                    root / PROJECT_MANIFEST_FILENAME,
                    PROJECT_MANIFEST_FILENAME,
                )

                archive.writestr(
                    TRANSFER_INDEX_FILENAME,
                    json.dumps(
                        index,
                        ensure_ascii=False,
                        indent=2,
                        allow_nan=False,
                    ),
                )

                self._add_project_directory(
                    archive,
                    root,
                    manifest.blueprints.directory,
                )

                documentation = root / "documentation"

                if documentation.is_dir():
                    self._add_project_directory(
                        archive,
                        root,
                        "documentation",
                    )

                for record in records:
                    asset_path = self.storage.resolve_asset(
                        root,
                        manifest,
                        record["relative_path"],
                    )

                    if not asset_path.is_file():
                        raise FileNotFoundError(f"Cannot export missing asset: {record['id']}")

                    digest, size = self._file_digest(asset_path)

                    if digest != record["sha256"] or size != record["size_bytes"]:
                        raise ValueError(f"Asset integrity verification failed: {record['id']}")

                    archive.write(
                        asset_path,
                        f"assets/{record['relative_path']}",
                    )

            temporary.replace(destination)

        except Exception:
            temporary.unlink(missing_ok=True)
            raise

        return destination

    def import_project(
        self,
        archive_path: str | Path,
        destination: str | Path,
        *,
        storage_mode: str = "project",
    ):
        """Import a project archive without overwriting existing data."""

        if storage_mode not in {"project", "external"}:
            raise ValueError("Storage mode must be 'project' or 'external'.")

        archive_path = Path(archive_path).expanduser().resolve()
        destination = Path(destination).expanduser().resolve()

        if not archive_path.is_file():
            raise FileNotFoundError(f"Project archive does not exist: {archive_path}")

        if destination.exists():
            raise FileExistsError(f"Project destination already exists: {destination}")

        destination.parent.mkdir(parents=True, exist_ok=True)

        with tempfile.TemporaryDirectory(
            prefix=".wce-import-",
            dir=destination.parent,
        ) as temporary_directory:
            staging = Path(temporary_directory) / "project"

            try:
                manifest, index = self._validate_and_extract(
                    archive_path,
                    staging,
                )

                if storage_mode == "external":
                    manifest = manifest.model_copy(
                        update={
                            "assets": manifest.assets.model_copy(
                                update={"storage_mode": "external"}
                            )
                        }
                    )
                    manifest = ProjectManifest.model_validate(manifest.model_dump(mode="python"))

                write_project_manifest(staging, manifest)

                # All project-local assets are installed in staging.
                # External assets are handled separately by the configured
                # ProjectStorageService root.
                if storage_mode == "external":
                    raise NotImplementedError(
                        "External-storage import is reserved for the next "
                        "transfer implementation pass. Use project storage "
                        "for this import."
                    )

                self._install_assets(staging, manifest, index["assets"])

                # Verify every restored asset before registration.
                self._verify_restored_assets(
                    staging,
                    manifest,
                    index["assets"],
                )

                # Atomic directory installation. No existing destination
                # can be replaced because it was rejected above.
                staging.rename(destination)

                try:
                    self.projects.register(manifest, destination)
                    self.catalog.import_project_records(
                        manifest.project.id,
                        index["assets"],
                    )
                except Exception:
                    # Roll back registration and project files if catalog
                    # installation fails.
                    try:
                        self.projects.remove(manifest.project.id)
                    except KeyError:
                        pass

                    import shutil

                    shutil.rmtree(destination, ignore_errors=True)
                    raise

                return self.projects.get(manifest.project.id)

            except Exception:
                raise

    def _validate_and_extract(
        self,
        archive_path: Path,
        staging: Path,
    ) -> tuple[ProjectManifest, dict[str, Any]]:
        """Validate archive structure and extract safe project files."""

        staging.mkdir(parents=True, exist_ok=False)

        with zipfile.ZipFile(archive_path, "r") as archive:
            entries = archive.infolist()

            if len(entries) > MAX_ARCHIVE_FILES:
                raise ValueError("Project archive contains too many entries.")

            total_size = sum(entry.file_size for entry in entries)

            if total_size > MAX_ARCHIVE_SIZE:
                raise ValueError("Project archive exceeds the size limit.")

            names: set[str] = set()

            for entry in entries:
                self._validate_archive_entry(entry)

                if entry.filename in names:
                    raise ValueError(f"Duplicate archive entry: {entry.filename}")

                names.add(entry.filename)

            required = {
                PROJECT_MANIFEST_FILENAME,
                TRANSFER_INDEX_FILENAME,
            }

            if not required.issubset(names):
                raise ValueError("Project archive is missing required files.")

            manifest_data = yaml.safe_load(
                archive.read(PROJECT_MANIFEST_FILENAME)
            )

            manifest = ProjectManifest.model_validate(manifest_data)

            index = json.loads(archive.read(TRANSFER_INDEX_FILENAME))

            if index.get("format_version") != TRANSFER_FORMAT_VERSION:
                raise ValueError("Unsupported WCE project transfer format version.")

            if index.get("project_id") != manifest.project.id:
                raise ValueError("Archive project identity does not match its manifest.")

            if not isinstance(index.get("assets"), list):
                raise ValueError("Archive asset index is invalid.")

            for entry in entries:
                if entry.is_dir():
                    continue

                relative = PurePosixPath(entry.filename)

                if relative.parts[0] not in {
                    PROJECT_MANIFEST_FILENAME,
                    TRANSFER_INDEX_FILENAME,
                    manifest.blueprints.directory.split("/")[0],
                    "documentation",
                    "assets",
                }:
                    raise ValueError(f"Unexpected project archive entry: {entry.filename}")

                target = staging.joinpath(*relative.parts)
                target.parent.mkdir(parents=True, exist_ok=True)

                with archive.open(entry, "r") as source:
                    with target.open("xb") as output:
                        while chunk := source.read(1024 * 1024):
                            output.write(chunk)

        return manifest, index

    @staticmethod
    def _validate_archive_entry(entry: zipfile.ZipInfo) -> None:
        """Reject unsafe ZIP entry names and Unix symbolic links."""

        name = entry.filename

        if not name or "\\" in name:
            raise ValueError("Archive contains an invalid path.")

        path = PurePosixPath(name)

        if (
            path.is_absolute()
            or ".." in path.parts
            or any(part in {"", "."} for part in path.parts)
        ):
            raise ValueError(f"Archive contains an unsafe path: {name}")

        mode = entry.external_attr >> 16

        if stat.S_ISLNK(mode):
            raise ValueError(f"Archive contains a symbolic link: {name}")

    @staticmethod
    def _add_project_directory(
        archive: zipfile.ZipFile,
        root: Path,
        relative_directory: str,
    ) -> None:
        """Add a project directory while rejecting symbolic links."""

        directory = root / relative_directory

        if not directory.exists():
            return

        for path in sorted(directory.rglob("*")):
            if path.is_symlink():
                raise ValueError(f"Project contains a symbolic link: {path}")

            if not path.is_file():
                continue

            relative = path.relative_to(root).as_posix()
            archive.write(path, relative)

    @staticmethod
    def _file_digest(path: Path) -> tuple[str, int]:
        digest = hashlib.sha256()
        size = 0

        with path.open("rb") as file:
            while chunk := file.read(1024 * 1024):
                digest.update(chunk)
                size += len(chunk)

        return digest.hexdigest(), size

    def _install_assets(
        self,
        staging: Path,
        manifest: ProjectManifest,
        records: list[dict[str, Any]],
    ) -> None:
        """Validate asset files and install them in the configured storage root."""
        root = self.storage.project_asset_root(staging, manifest)
        root.mkdir(parents=True, exist_ok=True)

        for record in records:
            relative = self.storage._safe_relative_path(
                record["relative_path"]
            )

            source = staging / "assets" / relative
            destination = root / relative

            try:
                destination.resolve().relative_to(root.resolve())
            except ValueError as exc:
                raise ValueError(
                    "Imported asset escapes the project storage root."
                ) from exc

            if not source.is_file():
                raise FileNotFoundError(
                    f"Archive is missing asset: {record['id']}"
                )

            # Verify the extracted archive content before installing it.
            source_size = source.stat().st_size
            expected_size = record["size_bytes"]

            if source_size != expected_size:
                raise ValueError(
                    f"Asset size mismatch for {record['id']}: "
                    f"expected {expected_size}, received {source_size}."
                )

            digest = hashlib.sha256()

            with source.open("rb") as asset_file:
                for chunk in iter(
                    lambda: asset_file.read(1024 * 1024),
                    b"",
                ):
                    digest.update(chunk)

            if digest.hexdigest() != record["sha256"]:
                raise ValueError(
                    f"Asset checksum mismatch for {record['id']}."
                )

            source_resolved = source.resolve()
            destination_resolved = destination.resolve()

            # Project-local extraction already places the asset at its
            # final destination. Do not attempt to copy a file onto itself.
            if source_resolved == destination_resolved:
                continue

            destination.parent.mkdir(parents=True, exist_ok=True)

            if destination.exists():
                raise FileExistsError(
                    f"Asset destination already exists: {destination}"
                )

            shutil.copy2(source, destination)

    def _verify_restored_assets(
        self,
        staging: Path,
        manifest: ProjectManifest,
        records: list[dict[str, Any]],
    ) -> None:
        """Verify restored files against the portable asset index."""

        for record in records:
            path = self.storage.resolve_asset(
                staging,
                manifest,
                record["relative_path"],
            )

            if not path.is_file():
                raise FileNotFoundError(f"Restored asset is missing: {record['id']}")

            digest, size = self._file_digest(path)

            if digest != record["sha256"] or size != record["size_bytes"]:
                raise ValueError(f"Restored asset failed integrity verification: {record['id']}")
