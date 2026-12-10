"""Basic cross-platform hardware capability detection."""

from __future__ import annotations

import json
import os
import platform
import shutil
from dataclasses import asdict, dataclass
from pathlib import Path

from worldengine.storage import StorageLayout


def detect_memory_bytes() -> int | None:
    """Return detected physical memory in bytes when available."""

    if hasattr(os, "sysconf"):
        try:
            page_size = os.sysconf("SC_PAGE_SIZE")
            page_count = os.sysconf("SC_PHYS_PAGES")
            return int(page_size * page_count)
        except (OSError, ValueError, TypeError):
            pass

    return None


def _existing_parent(path: Path) -> Path:
    """Find an existing directory suitable for disk usage inspection."""

    candidate = path

    while not candidate.exists() and candidate != candidate.parent:
        candidate = candidate.parent

    return candidate


@dataclass(frozen=True)
class HardwareReport:
    """Basic machine capability report."""

    operating_system: str
    operating_system_version: str
    architecture: str
    processor: str
    logical_cpu_count: int | None
    physical_memory_bytes: int | None
    workspace_free_bytes: int | None
    external_storage_free_bytes: int | None
    gpu_detection: str = "not_implemented"

    def to_dict(self) -> dict[str, object]:
        """Return a JSON-compatible representation."""

        return asdict(self)

    def to_json(self) -> str:
        """Return formatted JSON."""

        return json.dumps(self.to_dict(), indent=2)


def _free_bytes(path: Path) -> int | None:
    try:
        target = _existing_parent(path)
        return shutil.disk_usage(target).free
    except OSError:
        return None


def inspect_hardware(layout: StorageLayout) -> HardwareReport:
    """Inspect basic hardware and configured storage."""

    external_free = None

    if layout.data_root != layout.workspace_root / "data":
        external_free = _free_bytes(layout.data_root)

    return HardwareReport(
        operating_system=platform.system(),
        operating_system_version=platform.version(),
        architecture=platform.machine(),
        processor=platform.processor() or "Unknown",
        logical_cpu_count=os.cpu_count(),
        physical_memory_bytes=detect_memory_bytes(),
        workspace_free_bytes=_free_bytes(layout.workspace_root),
        external_storage_free_bytes=external_free,
    )
