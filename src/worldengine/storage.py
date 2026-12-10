"""Portable storage layout and asset path management."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from worldengine.config import Settings

ASSET_CATEGORIES = (
    "assets",
    "references",
    "models",
    "generated",
    "cache",
    "checkpoints",
)


@dataclass(frozen=True)
class StorageLayout:
    """Resolved storage locations."""

    workspace_root: Path
    state_root: Path
    logs_root: Path
    temporary_root: Path
    data_root: Path
    external_storage: bool = False

    @classmethod
    def from_settings(cls, settings: Settings) -> StorageLayout:
        workspace = settings.workspace_root
        external = settings.external_storage_root

        if external is not None:
            data_root = external
        else:
            data_root = workspace / "data"

        return cls(
            workspace_root=workspace,
            state_root=workspace / "state",
            logs_root=workspace / "logs",
            temporary_root=workspace / "temporary",
            data_root=data_root,
            external_storage=external is not None,
        )

    def category_path(self, category: str) -> Path:
        """Return a supported asset category directory."""

        if category not in ASSET_CATEGORIES:
            raise ValueError(f"Unsupported storage category: {category}")

        return self.data_root / category

    def ensure_internal_layout(self) -> None:
        """Create operational directories on internal storage."""

        for directory in (
            self.workspace_root,
            self.state_root,
            self.logs_root,
            self.temporary_root,
        ):
            directory.mkdir(parents=True, exist_ok=True)

    def ensure_layout(self) -> None:
        """Create the complete storage layout."""

        self.ensure_internal_layout()

        if self.external_storage:
            if not self.data_root.exists():
                raise FileNotFoundError(
                    "Configured external storage is unavailable: "
                    f"{self.data_root}. Connect the drive and verify its path."
                )

            if not self.data_root.is_dir():
                raise NotADirectoryError(
                    f"External storage root is not a directory: {self.data_root}"
                )

        for category in ASSET_CATEGORIES:
            self.category_path(category).mkdir(
                parents=True,
                exist_ok=True,
            )

    def resolve_asset_path(
        self,
        category: str,
        relative_path: str | Path,
    ) -> Path:
        """Resolve an asset path while preventing directory traversal."""

        root = self.category_path(category).resolve()
        relative = Path(relative_path)

        if relative.is_absolute():
            raise ValueError("Asset paths must be relative.")

        if ".." in relative.parts:
            raise ValueError("Asset paths cannot traverse parent directories.")

        candidate = (root / relative).resolve()

        try:
            candidate.relative_to(root)
        except ValueError as exc:
            raise ValueError(
                "Asset path escapes its configured storage root."
            ) from exc

        return candidate