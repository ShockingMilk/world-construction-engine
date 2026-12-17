"""Tests for provisioning Nuitka's Windows Dependency Walker prerequisite."""

from __future__ import annotations

from io import BytesIO
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

import pytest

from scripts.install_nuitka_dependency_walker import (
    DEPENDENCY_WALKER_URL,
    DOWNLOAD_TIMEOUT_SECONDS,
    install_dependency_walker,
)


def make_dependency_walker_archive(
    *,
    executable_name: str = "depends.exe",
    executable_data: bytes = b"dependency-walker-executable",
) -> bytes:
    """Create an in-memory Dependency Walker ZIP archive."""

    buffer = BytesIO()

    with ZipFile(buffer, "w", compression=ZIP_DEFLATED) as archive:
        archive.writestr(executable_name, executable_data)

    return buffer.getvalue()


class FakeResponse:
    """Minimal context-managed HTTP response fixture."""

    def __init__(self, content: bytes) -> None:
        self.content = content

    def __enter__(self) -> FakeResponse:
        return self

    def __exit__(self, *args: object) -> None:
        return None

    def read(self) -> bytes:
        return self.content


def test_installs_dependency_walker_into_nuitka_cache(
    tmp_path: Path,
) -> None:
    local_app_data = tmp_path / "AppData" / "Local"
    local_app_data.mkdir(parents=True)

    executable_data = b"verified-dependency-walker"
    archive_data = make_dependency_walker_archive(
        executable_data=executable_data,
    )

    requested: list[tuple[str, int]] = []

    def fake_opener(url: str, *, timeout: int) -> FakeResponse:
        requested.append((url, timeout))
        return FakeResponse(archive_data)

    destination = install_dependency_walker(
        local_app_data,
        opener=fake_opener,
    )

    expected_destination = (
        local_app_data
        / "Nuitka"
        / "Nuitka"
        / "Cache"
        / "downloads"
        / "depends"
        / "x86_64"
        / "depends.exe"
    )

    assert destination == expected_destination
    assert destination.read_bytes() == executable_data
    assert requested == [
        (
            DEPENDENCY_WALKER_URL,
            DOWNLOAD_TIMEOUT_SECONDS,
        )
    ]


def test_installer_accepts_executable_in_nested_archive_directory(
    tmp_path: Path,
) -> None:
    local_app_data = tmp_path / "Local"
    local_app_data.mkdir()

    archive_data = make_dependency_walker_archive(
        executable_name="dependency-tools/depends.exe",
    )

    destination = install_dependency_walker(
        local_app_data,
        opener=lambda url, timeout: FakeResponse(archive_data),
    )

    assert destination.name == "depends.exe"
    assert destination.is_file()


def test_installer_rejects_invalid_zip_archive(
    tmp_path: Path,
) -> None:
    local_app_data = tmp_path / "Local"
    local_app_data.mkdir()

    with pytest.raises(
        ValueError,
        match="not a valid ZIP archive",
    ):
        install_dependency_walker(
            local_app_data,
            opener=lambda url, timeout: FakeResponse(b"not a zip archive"),
        )


def test_installer_rejects_archive_without_dependency_walker(
    tmp_path: Path,
) -> None:
    local_app_data = tmp_path / "Local"
    local_app_data.mkdir()

    archive_data = make_dependency_walker_archive(
        executable_name="readme.txt",
        executable_data=b"not the executable",
    )

    with pytest.raises(
        ValueError,
        match="exactly one depends.exe",
    ):
        install_dependency_walker(
            local_app_data,
            opener=lambda url, timeout: FakeResponse(archive_data),
        )


def test_installer_rejects_duplicate_dependency_walker_files(
    tmp_path: Path,
) -> None:
    local_app_data = tmp_path / "Local"
    local_app_data.mkdir()

    buffer = BytesIO()

    with ZipFile(buffer, "w") as archive:
        archive.writestr("first/depends.exe", b"first")
        archive.writestr("second/depends.exe", b"second")

    with pytest.raises(
        ValueError,
        match="exactly one depends.exe",
    ):
        install_dependency_walker(
            local_app_data,
            opener=lambda url, timeout: FakeResponse(buffer.getvalue()),
        )


def test_installer_rejects_empty_executable(
    tmp_path: Path,
) -> None:
    local_app_data = tmp_path / "Local"
    local_app_data.mkdir()

    archive_data = make_dependency_walker_archive(
        executable_data=b"",
    )

    with pytest.raises(
        ValueError,
        match="empty executable",
    ):
        install_dependency_walker(
            local_app_data,
            opener=lambda url, timeout: FakeResponse(archive_data),
        )


def test_installer_requires_existing_local_app_data(
    tmp_path: Path,
) -> None:
    with pytest.raises(
        FileNotFoundError,
        match="LOCALAPPDATA directory does not exist",
    ):
        install_dependency_walker(
            tmp_path / "missing",
            opener=lambda url, timeout: FakeResponse(b""),
        )


def test_windows_workflow_provisions_dependency_walker_before_build() -> None:
    workflow = (
        Path(__file__).resolve().parents[1] / ".github" / "workflows" / "desktop-package.yml"
    ).read_text(encoding="utf-8")

    provision_step = workflow.index("Provision Nuitka Dependency Walker")
    build_step = workflow.index("Build Windows application")

    assert provision_step < build_step
    assert "if: matrix.platform == 'windows'" in workflow
    assert "python scripts/install_nuitka_dependency_walker.py" in workflow
