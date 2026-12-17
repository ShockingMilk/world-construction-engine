"""Tests for native desktop deployment artifact verification."""

from __future__ import annotations

import plistlib
import struct
from pathlib import Path

import pytest

from scripts.verify_gui_artifact import (
    _elf_architecture,
    _mach_o_architectures,
    _pe_architecture,
    normalize_architecture,
    verify_linux_artifact,
    verify_macos_bundle,
    verify_windows_artifact,
)


def make_pe(
    path: Path,
    machine: int = 0x8664,
) -> Path:
    """Write a minimal PE header fixture."""

    data = bytearray(128)
    data[:2] = b"MZ"

    struct.pack_into(
        "<I",
        data,
        0x3C,
        64,
    )

    data[64:68] = b"PE\0\0"

    struct.pack_into(
        "<H",
        data,
        68,
        machine,
    )

    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)

    return path


def make_elf(
    path: Path,
    machine: int = 62,
) -> Path:
    """Write a minimal ELF header fixture."""

    data = bytearray(64)
    data[:4] = b"\x7fELF"
    data[4] = 2
    data[5] = 1
    data[6] = 1

    struct.pack_into(
        "<H",
        data,
        18,
        machine,
    )

    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    path.chmod(0o755)

    return path


def make_macho(
    path: Path,
    cpu_type: int = 0x0100000C,
) -> Path:
    """Write a minimal little-endian 64-bit Mach-O header fixture."""

    data = bytearray(32)
    data[:4] = b"\xcf\xfa\xed\xfe"

    struct.pack_into(
        "<I",
        data,
        4,
        cpu_type,
    )

    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)

    return path


def test_normalize_architecture_handles_common_aliases() -> None:
    assert normalize_architecture("AMD64") == "x86_64"
    assert normalize_architecture("aarch64") == "arm64"
    assert normalize_architecture("i686") == "x86"


def test_pe_architecture_reads_x64_machine(tmp_path: Path) -> None:
    executable = make_pe(tmp_path / "wce_gui_launcher.exe")

    assert _pe_architecture(executable) == "x86_64"


def test_pe_architecture_rejects_invalid_signature(
    tmp_path: Path,
) -> None:
    executable = tmp_path / "invalid.exe"
    executable.write_bytes(b"not a PE executable")

    with pytest.raises(
        ValueError,
        match="DOS/PE signature",
    ):
        _pe_architecture(executable)


def test_pe_architecture_rejects_unknown_machine(
    tmp_path: Path,
) -> None:
    executable = make_pe(
        tmp_path / "unknown.exe",
        machine=0x9999,
    )

    with pytest.raises(
        ValueError,
        match="Unsupported Windows PE machine",
    ):
        _pe_architecture(executable)


def test_windows_verifier_requires_exactly_one_artifact(
    tmp_path: Path,
) -> None:
    dist = tmp_path / "dist"
    dist.mkdir()

    with pytest.raises(
        ValueError,
        match="found 0",
    ):
        verify_windows_artifact(dist, "x86_64")

    make_pe(dist / "wce_gui_launcher.exe")

    assert verify_windows_artifact(dist, "x86_64").name == "wce_gui_launcher.exe"

    make_pe(dist / "nested" / "wce_gui_launcher.exe")

    with pytest.raises(
        ValueError,
        match="found 2",
    ):
        verify_windows_artifact(dist, "x86_64")


def test_windows_verifier_rejects_architecture_mismatch(
    tmp_path: Path,
) -> None:
    dist = tmp_path / "dist"
    dist.mkdir()

    make_pe(dist / "wce_gui_launcher.exe")

    with pytest.raises(
        ValueError,
        match="Architecture mismatch",
    ):
        verify_windows_artifact(dist, "arm64")


def test_elf_architecture_reads_x64_machine(
    tmp_path: Path,
) -> None:
    executable = make_elf(tmp_path / "wce_gui_launcher.bin")

    assert _elf_architecture(executable) == "x86_64"


def test_elf_architecture_rejects_invalid_signature(
    tmp_path: Path,
) -> None:
    executable = tmp_path / "invalid.bin"
    executable.write_bytes(b"not an ELF executable")

    with pytest.raises(
        ValueError,
        match="ELF signature",
    ):
        _elf_architecture(executable)


def test_elf_architecture_rejects_invalid_byte_order(
    tmp_path: Path,
) -> None:
    executable = make_elf(tmp_path / "invalid.bin")

    data = bytearray(executable.read_bytes())
    data[5] = 0
    executable.write_bytes(data)

    with pytest.raises(
        ValueError,
        match="invalid byte order",
    ):
        _elf_architecture(executable)


def test_linux_verifier_requires_executable_permission(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    dist = tmp_path / "dist"
    dist.mkdir()

    executable = make_elf(dist / "wce_gui_launcher.bin")
    executable.chmod(0o644)

    monkeypatch.setattr(
        "scripts.verify_gui_artifact.os.access",
        lambda path, mode: False,
    )

    with pytest.raises(
        ValueError,
        match="not marked executable",
    ):
        verify_linux_artifact(dist, "x86_64")


def test_linux_verifier_rejects_architecture_mismatch(
    tmp_path: Path,
) -> None:
    dist = tmp_path / "dist"
    dist.mkdir()

    make_elf(dist / "wce_gui_launcher.bin")

    with pytest.raises(
        ValueError,
        match="Architecture mismatch",
    ):
        verify_linux_artifact(dist, "arm64")


def test_macho_architecture_reads_arm64_header(
    tmp_path: Path,
) -> None:
    executable = make_macho(tmp_path / "wce_gui_launcher")

    assert _mach_o_architectures(executable.read_bytes()) == {"arm64"}


def test_macho_architecture_rejects_unknown_header() -> None:
    with pytest.raises(
        ValueError,
        match="recognized Mach-O",
    ):
        _mach_o_architectures(b"not a Mach-O executable")


def test_macho_architecture_rejects_truncated_header() -> None:
    with pytest.raises(
        ValueError,
        match="truncated",
    ):
        _mach_o_architectures(b"\xcf\xfa\xed\xfe")


def test_macos_verifier_checks_bundle_metadata_and_executable(
    tmp_path: Path,
) -> None:
    bundle = tmp_path / "World Construction Engine.app"

    contents = bundle / "Contents"
    executable_directory = contents / "MacOS"
    executable_directory.mkdir(parents=True)

    executable = make_macho(executable_directory / "wce_gui_launcher")

    info_plist = contents / "Info.plist"

    info_plist.write_bytes(
        plistlib.dumps(
            {
                "CFBundlePackageType": "APPL",
                "CFBundleDisplayName": "World Construction Engine",
                "CFBundleName": "World Construction Engine",
                "CFBundleShortVersionString": "0.1.0",
                "CFBundleVersion": "0.1.0",
                "CFBundleExecutable": "wce_gui_launcher",
            }
        )
    )

    assert verify_macos_bundle(bundle, "arm64") == executable


def test_macos_verifier_rejects_wrong_bundle_identity(
    tmp_path: Path,
) -> None:
    bundle = tmp_path / "World Construction Engine.app"

    contents = bundle / "Contents"
    executable_directory = contents / "MacOS"
    executable_directory.mkdir(parents=True)

    make_macho(executable_directory / "wce_gui_launcher")

    (contents / "Info.plist").write_bytes(
        plistlib.dumps(
            {
                "CFBundlePackageType": "APPL",
                "CFBundleDisplayName": "Wrong Name",
                "CFBundleName": "Wrong Name",
                "CFBundleShortVersionString": "0.1.0",
                "CFBundleVersion": "0.1.0",
                "CFBundleExecutable": "wce_gui_launcher",
            }
        )
    )

    with pytest.raises(
        ValueError,
        match="CFBundleDisplayName",
    ):
        verify_macos_bundle(bundle, "arm64")


def test_macos_verifier_rejects_architecture_mismatch(
    tmp_path: Path,
) -> None:
    bundle = tmp_path / "World Construction Engine.app"

    contents = bundle / "Contents"
    executable_directory = contents / "MacOS"
    executable_directory.mkdir(parents=True)

    make_macho(executable_directory / "wce_gui_launcher")

    (contents / "Info.plist").write_bytes(
        plistlib.dumps(
            {
                "CFBundlePackageType": "APPL",
                "CFBundleDisplayName": "World Construction Engine",
                "CFBundleName": "World Construction Engine",
                "CFBundleShortVersionString": "0.1.0",
                "CFBundleVersion": "0.1.0",
                "CFBundleExecutable": "wce_gui_launcher",
            }
        )
    )

    with pytest.raises(
        ValueError,
        match="Architecture mismatch",
    ):
        verify_macos_bundle(bundle, "x86_64")
