"""Portable WCE project import and export."""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import stat
import tempfile
import zipfile
from pathlib import Path, PurePosixPath, PureWindowsPath
from typing import Any

import yaml
from pydantic import ValidationError

from worldengine.assets.catalog import AssetCatalog
from worldengine.assets.models import AssetRecord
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
MAX_ARCHIVE_ENTRY_SIZE = 10 * 1024 * 1024 * 1024
MAX_METADATA_SIZE = 10 * 1024 * 1024
MAX_COMPRESSION_RATIO = 1_000
COMPRESSION_RATIO_CHECK_SIZE = 1024 * 1024


class ProjectTransferService:
    """Export and import portable project archives."""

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
        """Export a project and publish the archive without overwriting.

        Each export writes to a unique temporary file in the destination
        directory. The completed archive is published with a create-only
        hard link, which makes competing exports to the same destination
        mutually exclusive without replacing an existing file.
        """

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

        file_descriptor, temporary_name = tempfile.mkstemp(
            prefix=f".{destination.name}.",
            suffix=".tmp",
            dir=destination.parent,
        )
        os.close(file_descriptor)
        temporary = Path(temporary_name)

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

            # os.link is atomic and fails if destination already exists.
            # Do not fall back to replace(), which could overwrite a
            # competing export or a file created after the initial check.
            os.link(temporary, destination)

        finally:
            temporary.unlink(missing_ok=True)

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

        project_installed = False
        external_installed = False
        registration_created = False
        external_stage: Path | None = None
        external_asset_root: Path | None = None
        external_directories_created: list[Path] = []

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

                manifest = self._manifest_for_storage_mode(
                    manifest,
                    storage_mode,
                )
                records = self._records_for_storage_mode(
                    index["assets"],
                    storage_mode,
                )

                write_project_manifest(staging, manifest)

                self._verify_archive_assets(
                    staging,
                    records,
                )

                if storage_mode == "project":
                    self._install_project_assets(
                        staging,
                        manifest,
                        records,
                    )
                    self._verify_assets_at_root(
                        self.storage.project_asset_root(staging, manifest),
                        records,
                    )
                else:
                    (
                        external_asset_root,
                        external_stage,
                        external_directories_created,
                    ) = self._prepare_external_assets(
                        destination,
                        manifest,
                        staging,
                        records,
                    )

                # Reserve the destination exclusively. Moving the staged
                # contents into this new directory avoids replacing an
                # existing empty directory in a rename race.
                destination.mkdir(parents=False, exist_ok=False)
                project_installed = True

                for child in staging.iterdir():
                    child.rename(destination / child.name)

                if external_stage is not None and external_asset_root is not None:
                    external_stage.rename(external_asset_root)
                    external_stage = None
                    external_installed = True

                self.projects.register_new(manifest, destination)
                registration_created = True

                self.catalog.import_project_records(
                    manifest.project.id,
                    records,
                )

                return self.projects.get(manifest.project.id)

            except Exception:
                if registration_created:
                    self.projects.remove_if_matches(
                        manifest.project.id,
                        destination,
                    )

                if project_installed:
                    shutil.rmtree(destination, ignore_errors=True)

                if external_installed and external_asset_root is not None:
                    shutil.rmtree(external_asset_root, ignore_errors=True)

                if external_stage is not None:
                    shutil.rmtree(external_stage, ignore_errors=True)

                for directory in reversed(external_directories_created):
                    try:
                        directory.rmdir()
                    except OSError:
                        pass

                raise

    @staticmethod
    def _manifest_for_storage_mode(
        manifest: ProjectManifest,
        storage_mode: str,
    ) -> ProjectManifest:
        """Return a validated manifest using the requested import mode."""

        updated = manifest.model_copy(
            update={"assets": manifest.assets.model_copy(update={"storage_mode": storage_mode})}
        )
        return ProjectManifest.model_validate(updated.model_dump(mode="python"))

    @staticmethod
    def _records_for_storage_mode(
        records: list[dict[str, Any]],
        storage_mode: str,
    ) -> list[dict[str, Any]]:
        """Set every imported asset record to the destination storage mode."""

        return [
            {
                **record,
                "storage_mode": storage_mode,
            }
            for record in records
        ]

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
            entry_kinds: dict[str, bool] = {}

            for entry in entries:
                self._validate_archive_entry(entry)

                normalized_name = entry.filename.rstrip("/")
                folded_name = normalized_name.casefold()

                if folded_name in names:
                    raise ValueError(f"Duplicate or case-colliding archive entry: {entry.filename}")

                names.add(folded_name)
                entry_kinds[folded_name] = entry.is_dir()

            self._validate_archive_path_conflicts(entry_kinds)

            required = {
                PROJECT_MANIFEST_FILENAME,
                TRANSFER_INDEX_FILENAME,
            }
            if not required.issubset(
                {name.rstrip("/") for name in (entry.filename for entry in entries)}
            ):
                raise ValueError("Project archive is missing required files.")

            manifest_entry = archive.getinfo(PROJECT_MANIFEST_FILENAME)
            index_entry = archive.getinfo(TRANSFER_INDEX_FILENAME)

            if (
                manifest_entry.file_size > MAX_METADATA_SIZE
                or index_entry.file_size > MAX_METADATA_SIZE
            ):
                raise ValueError("Project archive metadata exceeds the size limit.")

            try:
                manifest_data = yaml.safe_load(archive.read(PROJECT_MANIFEST_FILENAME))
                manifest = ProjectManifest.model_validate(manifest_data)
                index = json.loads(archive.read(TRANSFER_INDEX_FILENAME))
            except (yaml.YAMLError, json.JSONDecodeError, ValidationError) as exc:
                raise ValueError("Project archive metadata is invalid.") from exc

            if not isinstance(index, dict):
                raise ValueError("Project transfer index must be an object.")

            if index.get("format_version") != TRANSFER_FORMAT_VERSION:
                raise ValueError("Unsupported WCE project transfer format version.")

            if index.get("project_id") != manifest.project.id:
                raise ValueError("Archive project identity does not match its manifest.")

            records = self._validate_asset_records(
                index.get("assets"),
                manifest.project.id,
            )
            index["assets"] = records

            self._validate_manifest_directories(manifest)
            self._validate_archive_contents(
                entries,
                manifest,
                records,
            )

            # Check identities before extracting any archive content.
            self.projects.assert_project_id_available(manifest.project.id)
            self.catalog.assert_asset_ids_available([record["id"] for record in records])

            for entry in entries:
                if entry.is_dir():
                    continue

                relative = PurePosixPath(entry.filename)
                target = staging.joinpath(*relative.parts)
                target.parent.mkdir(parents=True, exist_ok=True)

                with archive.open(entry, "r") as source:
                    with target.open("xb") as output:
                        while chunk := source.read(1024 * 1024):
                            output.write(chunk)

        return manifest, index

    @staticmethod
    def _validate_archive_entry(entry: zipfile.ZipInfo) -> None:
        """Reject unsafe paths, special files, encryption, and risky entries."""

        name = entry.filename

        if not name or "\x00" in name or "\\" in name:
            raise ValueError("Archive contains an invalid path.")

        if entry.flag_bits & 0x1:
            raise ValueError("Encrypted archive entries are not supported.")

        if entry.compress_type not in {
            zipfile.ZIP_STORED,
            zipfile.ZIP_DEFLATED,
        }:
            raise ValueError("Archive uses an unsupported compression method.")

        if entry.file_size < 0 or entry.compress_size < 0:
            raise ValueError("Archive contains invalid file-size metadata.")

        if entry.file_size > MAX_ARCHIVE_ENTRY_SIZE:
            raise ValueError("Archive entry exceeds the size limit.")

        if entry.file_size >= COMPRESSION_RATIO_CHECK_SIZE and entry.compress_size == 0:
            raise ValueError("Archive entry has an invalid compression ratio.")

        if entry.compress_size:
            ratio = entry.file_size / entry.compress_size
            if entry.file_size >= COMPRESSION_RATIO_CHECK_SIZE and ratio > MAX_COMPRESSION_RATIO:
                raise ValueError("Archive entry compression ratio is excessive.")

        path_text = name[:-1] if entry.is_dir() and name.endswith("/") else name

        if not path_text or "//" in path_text:
            raise ValueError("Archive contains an invalid path.")

        path = PurePosixPath(path_text)
        windows = PureWindowsPath(path_text)

        if (
            path.is_absolute()
            or windows.is_absolute()
            or windows.drive
            or any(part in {"", ".", ".."} for part in path_text.split("/"))
        ):
            raise ValueError(f"Archive contains an unsafe path: {name}")

        mode = entry.external_attr >> 16
        file_type = stat.S_IFMT(mode)

        if file_type == stat.S_IFLNK:
            raise ValueError(f"Archive contains a symbolic link: {name}")

        allowed_types = {0, stat.S_IFREG, stat.S_IFDIR}
        if file_type not in allowed_types:
            raise ValueError(f"Archive contains a special file: {name}")

        if entry.is_dir() and file_type == stat.S_IFREG:
            raise ValueError(f"Archive directory entry has a file mode: {name}")

        if not entry.is_dir() and file_type == stat.S_IFDIR:
            raise ValueError(f"Archive file entry has a directory mode: {name}")

    @staticmethod
    def _validate_archive_path_conflicts(
        entry_kinds: dict[str, bool],
    ) -> None:
        """Reject files used as parent directories by other entries."""

        names = set(entry_kinds)

        for name, is_directory in entry_kinds.items():
            parts = name.split("/")

            for index in range(1, len(parts)):
                parent = "/".join(parts[:index]).casefold()
                if parent in names and not entry_kinds[parent]:
                    raise ValueError(f"Archive file conflicts with a directory path: {name}")

            if not is_directory:
                prefix = f"{name}/".casefold()
                if any(candidate.startswith(prefix) for candidate in names):
                    raise ValueError(f"Archive file conflicts with a child path: {name}")

    @staticmethod
    def _validate_manifest_directories(
        manifest: ProjectManifest,
    ) -> None:
        """Ensure configured project directories do not overlap reserved paths."""

        blueprint = ProjectTransferService._safe_archive_directory(
            manifest.blueprints.directory,
            "Blueprint",
        )
        assets = ProjectTransferService._safe_archive_directory(
            manifest.assets.directory,
            "Asset",
        )

        reserved = {
            (PROJECT_MANIFEST_FILENAME,),
            (TRANSFER_INDEX_FILENAME,),
            ("documentation",),
        }

        def overlaps(first: tuple[str, ...], second: tuple[str, ...]) -> bool:
            return first[: len(second)] == second or second[: len(first)] == first

        if overlaps(blueprint, assets):
            raise ValueError("Blueprint and asset directories cannot overlap.")

        for path in (blueprint, assets):
            for reserved_path in reserved:
                if overlaps(path, reserved_path):
                    raise ValueError(
                        "Configured project directories overlap a reserved transfer path."
                    )

        if blueprint[0] == "assets":
            raise ValueError("Blueprint directory cannot use the assets archive root.")

        if assets[0] == "assets" and len(assets) > 1:
            raise ValueError("Asset directory cannot be nested beneath the transfer staging root.")

    @staticmethod
    def _safe_archive_directory(
        value: str,
        label: str,
    ) -> tuple[str, ...]:
        """Validate and normalize a project-relative directory."""

        if not isinstance(value, str) or not value.strip():
            raise ValueError(f"{label} directory is invalid.")

        if "\\" in value or "\x00" in value:
            raise ValueError(f"{label} directory is invalid.")

        path = PurePosixPath(value)
        windows = PureWindowsPath(value)

        if (
            path.is_absolute()
            or windows.is_absolute()
            or windows.drive
            or any(part in {"", ".", ".."} for part in value.split("/"))
        ):
            raise ValueError(f"{label} directory must be a safe relative path.")

        return tuple(path.parts)

    def _validate_asset_records(
        self,
        records: Any,
        project_id: str,
    ) -> list[dict[str, Any]]:
        """Validate asset metadata and reject duplicate or unsafe paths."""

        if not isinstance(records, list):
            raise ValueError("Archive asset index is invalid.")

        validated: list[dict[str, Any]] = []
        seen_ids: set[str] = set()
        seen_paths: set[str] = set()

        for record in records:
            if not isinstance(record, dict):
                raise ValueError("Archive contains an invalid asset record.")

            try:
                asset = AssetRecord.model_validate(
                    {
                        **record,
                        "available": False,
                    }
                )
            except ValidationError as exc:
                raise ValueError("Archive contains an invalid asset record.") from exc

            if asset.project_id != project_id:
                raise ValueError("Asset record belongs to a different project.")

            if asset.id in seen_ids:
                raise ValueError(f"Duplicate asset ID in archive: {asset.id}")
            seen_ids.add(asset.id)

            relative = self._safe_asset_relative_path(asset.relative_path)
            folded_path = relative.casefold()

            if folded_path in seen_paths:
                raise ValueError(f"Duplicate or case-colliding asset path: {relative}")
            seen_paths.add(folded_path)

            normalized = asset.model_dump(mode="json", exclude={"available"})
            normalized["relative_path"] = relative
            validated.append(normalized)

        return validated

    @staticmethod
    def _safe_asset_relative_path(value: str) -> str:
        """Validate a portable asset-relative path."""

        if not isinstance(value, str) or not value.strip():
            raise ValueError("Asset path must be a safe relative path.")

        if "\\" in value or "\x00" in value:
            raise ValueError("Asset path must use safe POSIX separators.")

        path = PurePosixPath(value)
        windows = PureWindowsPath(value)

        if (
            path.is_absolute()
            or windows.is_absolute()
            or windows.drive
            or any(part in {"", ".", ".."} for part in value.split("/"))
        ):
            raise ValueError("Asset path must be a safe relative path.")

        return path.as_posix()

    def _validate_archive_contents(
        self,
        entries: list[zipfile.ZipInfo],
        manifest: ProjectManifest,
        records: list[dict[str, Any]],
    ) -> None:
        """Ensure every archive file belongs to an allowed project area."""

        blueprint_root = manifest.blueprints.directory.rstrip("/")
        expected_asset_files = {
            f"assets/{record['relative_path']}".casefold() for record in records
        }
        found_asset_files: set[str] = set()

        for entry in entries:
            name = entry.filename.rstrip("/")

            if name in {
                PROJECT_MANIFEST_FILENAME,
                TRANSFER_INDEX_FILENAME,
            }:
                if entry.is_dir():
                    raise ValueError("Archive metadata entries must be files.")
                continue

            allowed_blueprint = name == blueprint_root or name.startswith(f"{blueprint_root}/")
            allowed_documentation = name == "documentation" or name.startswith("documentation/")
            allowed_assets = name == "assets" or name.startswith("assets/")

            if not (allowed_blueprint or allowed_documentation or allowed_assets):
                raise ValueError(f"Unexpected project archive entry: {entry.filename}")

            if allowed_assets and not entry.is_dir():
                folded = name.casefold()
                if folded not in expected_asset_files:
                    raise ValueError(f"Archive contains an unreferenced asset file: {name}")
                found_asset_files.add(folded)

        missing = expected_asset_files - found_asset_files
        if missing:
            raise ValueError("Archive is missing asset files: " + ", ".join(sorted(missing)))

    @staticmethod
    def _add_project_directory(
        archive: zipfile.ZipFile,
        root: Path,
        relative_directory: str,
    ) -> None:
        """Add a project directory while rejecting symbolic links."""

        directory = root / relative_directory

        if directory.is_symlink():
            raise ValueError(f"Project directory is a symbolic link: {directory}")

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

    def _verify_archive_assets(
        self,
        staging: Path,
        records: list[dict[str, Any]],
    ) -> None:
        """Verify each extracted portable asset against its catalog record."""

        for record in records:
            source = staging / "assets" / record["relative_path"]

            if not source.is_file():
                raise FileNotFoundError(f"Archive is missing asset: {record['id']}")

            digest, size = self._file_digest(source)

            if digest != record["sha256"] or size != record["size_bytes"]:
                raise ValueError(f"Asset integrity verification failed: {record['id']}")

    def _install_project_assets(
        self,
        staging: Path,
        manifest: ProjectManifest,
        records: list[dict[str, Any]],
    ) -> None:
        """Install portable assets into the project's configured asset root."""

        if not records:
            return

        source_root = staging / "assets"
        destination_root = staging / self.storage._safe_relative_path(manifest.assets.directory)

        if source_root.resolve() == destination_root.resolve():
            return

        if destination_root.exists():
            raise FileExistsError(f"Project asset destination already exists: {destination_root}")

        destination_root.mkdir(parents=True, exist_ok=False)

        for record in records:
            relative = Path(*PurePosixPath(record["relative_path"]).parts)
            source = source_root / relative
            destination = destination_root / relative

            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, destination)

        shutil.rmtree(source_root, ignore_errors=True)

    def _prepare_external_assets(
        self,
        project_destination: Path,
        manifest: ProjectManifest,
        staging: Path,
        records: list[dict[str, Any]],
    ) -> tuple[Path, Path | None, list[Path]]:
        """Stage external assets beside their final destination."""

        external_root = self.storage.external_storage_root

        if external_root is None:
            raise ValueError("External-storage import requires a configured external storage root.")

        if not external_root.exists():
            raise FileNotFoundError(f"Configured external storage is unavailable: {external_root}")

        if not external_root.is_dir():
            raise NotADirectoryError(f"External storage root is not a directory: {external_root}")

        relative_asset_directory = self.storage._safe_relative_path(manifest.assets.directory)
        final_root = external_root / "projects" / manifest.project.id / relative_asset_directory

        try:
            final_root.relative_to(external_root)
        except ValueError as exc:
            raise ValueError("External asset destination escapes the configured root.") from exc

        # Asset-free projects do not need an external asset directory.
        # Return before creating any external parent directories.
        if not records:
            return final_root, None, []

        try:
            relative_to_root = final_root.relative_to(external_root)
        except ValueError as exc:
            raise ValueError("External asset destination escapes the configured root.") from exc

        created_directories: list[Path] = []
        current = external_root

        for part in relative_to_root.parts[:-1]:
            current = current / part

            if current.exists():
                if current.is_symlink() or not current.is_dir():
                    raise ValueError(f"External storage path component is unsafe: {current}")
            else:
                current.mkdir()
                created_directories.append(current)

        if final_root.exists() or final_root.is_symlink():
            raise FileExistsError(f"External asset destination already exists: {final_root}")

        external_stage = Path(
            tempfile.mkdtemp(
                prefix=".wce-assets-import-",
                dir=final_root.parent,
            )
        )

        try:
            source_root = staging / "assets"

            for record in records:
                relative = Path(*PurePosixPath(record["relative_path"]).parts)
                source = source_root / relative
                destination = external_stage / relative

                destination.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(source, destination)

            self._verify_assets_at_root(external_stage, records)
            shutil.rmtree(source_root, ignore_errors=True)

        except Exception:
            shutil.rmtree(external_stage, ignore_errors=True)
            for directory in reversed(created_directories):
                try:
                    directory.rmdir()
                except OSError:
                    pass
            raise

        return final_root, external_stage, created_directories

    def _verify_assets_at_root(
        self,
        root: Path,
        records: list[dict[str, Any]],
    ) -> None:
        """Verify installed asset files against their catalog records."""

        for record in records:
            relative = Path(*PurePosixPath(record["relative_path"]).parts)
            path = root / relative

            if not path.is_file():
                raise FileNotFoundError(f"Restored asset is missing: {record['id']}")

            digest, size = self._file_digest(path)

            if digest != record["sha256"] or size != record["size_bytes"]:
                raise ValueError(f"Restored asset failed integrity verification: {record['id']}")
