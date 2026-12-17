"""Install Dependency Walker into Nuitka's Windows download cache."""

from __future__ import annotations

import argparse
import os
import sys
import zipfile
from collections.abc import Callable
from io import BytesIO
from pathlib import Path
from urllib.request import urlopen

DEPENDENCY_WALKER_URL = "https://dependencywalker.com/depends22_x64.zip"
DOWNLOAD_TIMEOUT_SECONDS = 60


def install_dependency_walker(
    local_app_data: Path,
    *,
    opener: Callable = urlopen,
) -> Path:
    """Download and install the x64 Dependency Walker executable."""

    if not local_app_data.is_dir():
        raise FileNotFoundError(f"Windows LOCALAPPDATA directory does not exist: {local_app_data}")

    with opener(
        DEPENDENCY_WALKER_URL,
        timeout=DOWNLOAD_TIMEOUT_SECONDS,
    ) as response:
        archive_data = response.read()

    try:
        with zipfile.ZipFile(BytesIO(archive_data)) as archive:
            matches = [
                name for name in archive.namelist() if Path(name).name.lower() == "depends.exe"
            ]

            if len(matches) != 1:
                raise ValueError(
                    "Dependency Walker archive must contain exactly one "
                    f"depends.exe; found {len(matches)}."
                )

            executable_data = archive.read(matches[0])

    except zipfile.BadZipFile as exc:
        raise ValueError("The Dependency Walker download was not a valid ZIP archive.") from exc

    if not executable_data:
        raise ValueError("The Dependency Walker archive contained an empty executable.")

    destination_directory = (
        local_app_data / "Nuitka" / "Nuitka" / "Cache" / "downloads" / "depends" / "x86_64"
    )
    destination_directory.mkdir(parents=True, exist_ok=True)

    destination = destination_directory / "depends.exe"
    temporary_destination = destination.with_name("depends.exe.tmp")

    try:
        temporary_destination.write_bytes(executable_data)
        temporary_destination.replace(destination)

    finally:
        temporary_destination.unlink(missing_ok=True)

    if not destination.is_file() or destination.stat().st_size == 0:
        raise OSError("Dependency Walker installation could not be verified.")

    return destination


def build_parser() -> argparse.ArgumentParser:
    """Build command-line arguments."""

    return argparse.ArgumentParser(
        description="Install Dependency Walker into Nuitka's Windows cache."
    )


def main() -> int:
    """Install Dependency Walker using the current Windows user cache."""

    build_parser().parse_args()

    local_app_data_value = os.environ.get("LOCALAPPDATA")

    if not local_app_data_value:
        print(
            "Dependency Walker installation failed: LOCALAPPDATA is not set.",
            file=sys.stderr,
        )
        return 1

    try:
        destination = install_dependency_walker(Path(local_app_data_value))

    except (OSError, ValueError) as exc:
        print(
            f"Dependency Walker installation failed: {exc}",
            file=sys.stderr,
        )
        return 1

    print(f"Dependency Walker installed and verified: {destination}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
