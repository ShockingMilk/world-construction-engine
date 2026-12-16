"""Verify native standalone GUI deployment artifacts."""

from __future__ import annotations

import argparse
import os
import platform
import plistlib
import struct
import sys
from pathlib import Path

PE_MACHINE_ARCHITECTURES = {
    0x014C: "x86",
    0x8664: "x86_64",
    0xAA64: "arm64",
}

ELF_MACHINE_ARCHITECTURES = {
    3: "x86",
    40: "arm",
    62: "x86_64",
    183: "arm64",
}

MACH_CPU_ARCHITECTURES = {
    7: "x86",
    0x01000007: "x86_64",
    12: "arm",
    0x0100000C: "arm64",
}

MACH_O_MAGICS = {
    b"\xfe\xed\xfa\xce": ">",
    b"\xce\xfa\xed\xfe": "<",
    b"\xfe\xed\xfa\xcf": ">",
    b"\xcf\xfa\xed\xfe": "<",
}

FAT_MAGICS = {
    b"\xca\xfe\xba\xbe": (">", False),
    b"\xbe\xba\xfe\xca": ("<", False),
    b"\xca\xfe\xba\xbf": (">", True),
    b"\xbf\xba\xfe\xca": ("<", True),
}


def normalize_architecture(value: str) -> str:
    """Normalize common machine architecture names."""

    normalized = value.strip().lower().replace("-", "_")

    aliases = {
        "amd64": "x86_64",
        "x64": "x86_64",
        "i386": "x86",
        "i486": "x86",
        "i586": "x86",
        "i686": "x86",
        "aarch64": "arm64",
        "armv8": "arm64",
    }

    return aliases.get(normalized, normalized)


def host_architecture() -> str:
    """Return the normalized architecture of the current Python process."""

    return normalize_architecture(platform.machine())


def _read_exact(path: Path, minimum_size: int) -> bytes:
    """Read a binary file and ensure its header is large enough."""

    data = path.read_bytes()

    if len(data) < minimum_size:
        raise ValueError(f"Executable is too small to contain a valid header: {path}")

    return data


def _mach_o_architectures(data: bytes) -> set[str]:
    """Read supported thin or universal Mach-O architecture headers."""

    magic = data[:4]

    if magic in MACH_O_MAGICS:
        endian = MACH_O_MAGICS[magic]

        if len(data) < 8:
            raise ValueError("Mach-O executable has a truncated header.")

        cpu_type = struct.unpack(f"{endian}I", data[4:8])[0]
        architecture = MACH_CPU_ARCHITECTURES.get(cpu_type)

        if architecture is None:
            raise ValueError(f"Unsupported Mach-O CPU type: 0x{cpu_type:08x}")

        return {architecture}

    fat_format = FAT_MAGICS.get(magic)

    if fat_format is None:
        raise ValueError("File does not contain a recognized Mach-O header.")

    endian, is_64_bit = fat_format

    if len(data) < 8:
        raise ValueError("Universal Mach-O executable has a truncated header.")

    architecture_count = struct.unpack(
        f"{endian}I",
        data[4:8],
    )[0]

    if architecture_count < 1 or architecture_count > 64:
        raise ValueError("Universal Mach-O executable has an invalid architecture count.")

    entry_size = 32 if is_64_bit else 20
    required_size = 8 + architecture_count * entry_size

    if len(data) < required_size:
        raise ValueError("Universal Mach-O executable has a truncated architecture table.")

    architectures: set[str] = set()

    for index in range(architecture_count):
        offset = 8 + index * entry_size
        cpu_type = struct.unpack(
            f"{endian}I",
            data[offset : offset + 4],
        )[0]

        architecture = MACH_CPU_ARCHITECTURES.get(cpu_type)

        if architecture is not None:
            architectures.add(architecture)

    if not architectures:
        raise ValueError("Universal Mach-O executable contains no supported architectures.")

    return architectures


def _pe_architecture(path: Path) -> str:
    data = path.read_bytes()

    if len(data) < 2 or data[:2] != b"MZ":
        raise ValueError(f"Invalid DOS/PE signature: {path}")

    if len(data) < 64:
        raise ValueError(f"Executable is too small to contain a valid DOS header: {path}")

    pe_offset = struct.unpack_from("<I", data, 0x3C)[0]

    if pe_offset + 6 > len(data):
        raise ValueError(f"Executable is too small to contain a valid PE header: {path}")

    if data[pe_offset : pe_offset + 4] != b"PE\0\0":
        raise ValueError(f"Invalid DOS/PE signature: {path}")

    machine = struct.unpack_from("<H", data, pe_offset + 4)[0]

    architectures = {
        0x014C: "x86",
        0x8664: "x86_64",
        0xAA64: "arm64",
    }

    try:
        return architectures[machine]
    except KeyError as exc:
        raise ValueError(
            f"Unsupported Windows PE machine: 0x{machine:04X}"
        ) from exc


def _elf_architecture(path: Path) -> str:
    """Read the machine architecture from an ELF executable."""

    data = _read_exact(path, 20)

    if data[:4] != b"\x7fELF":
        raise ValueError(f"File does not have a valid ELF signature: {path}")

    if data[4] not in (1, 2):
        raise ValueError(f"ELF executable has an unsupported class: {path}")

    if data[5] == 1:
        endian = "<"
    elif data[5] == 2:
        endian = ">"
    else:
        raise ValueError(f"ELF executable has an invalid byte order: {path}")

    machine = struct.unpack(
        f"{endian}H",
        data[18:20],
    )[0]

    architecture = ELF_MACHINE_ARCHITECTURES.get(machine)

    if architecture is None:
        raise ValueError(f"Unsupported ELF machine type: {machine}")

    return architecture


def _verify_architecture(
    actual: set[str] | str,
    expected: str,
    artifact: Path,
) -> None:
    """Reject artifacts that do not contain the expected architecture."""

    expected = normalize_architecture(expected)
    actual_architectures = actual if isinstance(actual, set) else {actual}

    if expected not in actual_architectures:
        found = ", ".join(sorted(actual_architectures))

        raise ValueError(
            f"Architecture mismatch for {artifact}: expected {expected}, found {found}."
        )


def verify_macos_bundle(
    bundle_path: Path,
    expected_architecture: str,
) -> Path:
    """Verify a macOS application bundle and return its executable path."""

    if not bundle_path.is_dir() or bundle_path.suffix != ".app":
        raise FileNotFoundError(f"Expected a macOS .app bundle: {bundle_path}")

    info_plist = bundle_path / "Contents" / "Info.plist"

    if not info_plist.is_file():
        raise FileNotFoundError(f"Application Info.plist was not found: {info_plist}")

    metadata = plistlib.loads(info_plist.read_bytes())

    if not isinstance(metadata, dict):
        raise ValueError("Application Info.plist must contain a dictionary.")

    expected_metadata = {
        "CFBundlePackageType": "APPL",
        "CFBundleDisplayName": "World Construction Engine",
        "CFBundleName": "World Construction Engine",
        "CFBundleShortVersionString": "0.1.0",
        "CFBundleVersion": "0.1.0",
    }

    for key, expected_value in expected_metadata.items():
        if metadata.get(key) != expected_value:
            raise ValueError(
                f"Application metadata {key} must be "
                f"{expected_value!r}; found {metadata.get(key)!r}."
            )

    executable_name = metadata.get("CFBundleExecutable")

    if not isinstance(executable_name, str) or not executable_name:
        raise ValueError("Application Info.plist has no valid CFBundleExecutable value.")

    executable = bundle_path / "Contents" / "MacOS" / executable_name

    if not executable.is_file():
        raise FileNotFoundError(f"Application executable was not found: {executable}")

    architectures = _mach_o_architectures(executable.read_bytes())

    _verify_architecture(
        architectures,
        expected_architecture,
        executable,
    )

    return executable


def _find_single_artifact(
    dist_path: Path,
    filename: str,
) -> Path:
    """Find exactly one named executable under the deployment directory."""

    if not dist_path.is_dir():
        raise FileNotFoundError(f"Deployment output directory does not exist: {dist_path}")

    matches = sorted(path for path in dist_path.rglob(filename) if path.is_file())

    if len(matches) != 1:
        raise ValueError(
            f"Expected exactly one {filename} under {dist_path}; found {len(matches)}."
        )

    return matches[0]


def verify_windows_artifact(
    dist_path: Path,
    expected_architecture: str,
) -> Path:
    """Verify the generated Windows executable."""

    executable = _find_single_artifact(
        dist_path,
        "wce_gui_launcher.exe",
    )

    architecture = _pe_architecture(executable)

    _verify_architecture(
        architecture,
        expected_architecture,
        executable,
    )

    return executable


def verify_linux_artifact(
    dist_path: Path,
    expected_architecture: str,
) -> Path:
    """Verify the generated Linux executable."""

    executable = _find_single_artifact(
        dist_path,
        "wce_gui_launcher.bin",
    )

    if not os.access(executable, os.X_OK):
        raise ValueError(f"Linux deployment executable is not marked executable: {executable}")

    architecture = _elf_architecture(executable)

    _verify_architecture(
        architecture,
        expected_architecture,
        executable,
    )

    return executable


def build_parser() -> argparse.ArgumentParser:
    """Build command-line arguments."""

    parser = argparse.ArgumentParser(description="Verify a native WCE GUI deployment artifact.")

    parser.add_argument(
        "--platform",
        choices=("macos", "windows", "linux"),
        required=True,
    )

    parser.add_argument(
        "--dist",
        type=Path,
        default=Path("dist"),
    )

    parser.add_argument(
        "--expected-architecture",
        default=host_architecture(),
    )

    return parser


def main() -> int:
    """Verify the selected native deployment artifact."""

    arguments = build_parser().parse_args()

    try:
        if arguments.platform == "macos":
            artifact = verify_macos_bundle(
                arguments.dist / "World Construction Engine.app",
                arguments.expected_architecture,
            )

        elif arguments.platform == "windows":
            artifact = verify_windows_artifact(
                arguments.dist,
                arguments.expected_architecture,
            )

        else:
            artifact = verify_linux_artifact(
                arguments.dist,
                arguments.expected_architecture,
            )

    except (
        OSError,
        ValueError,
        plistlib.InvalidFileException,
    ) as exc:
        print(
            f"WCE artifact verification failed: {exc}",
            file=sys.stderr,
        )
        return 1

    print(f"WCE {arguments.platform} artifact verified.")
    print(f"Architecture: {normalize_architecture(arguments.expected_architecture)}")
    print(f"Executable: {artifact}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
