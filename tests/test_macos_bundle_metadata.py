"""Tests for macOS application bundle metadata."""

from __future__ import annotations

import plistlib
from pathlib import Path

import pytest

from scripts.set_macos_bundle_metadata import (
    BUNDLE_METADATA,
    update_bundle_metadata,
)


@pytest.fixture
def original_bundle_metadata() -> dict[str, object]:
    """Return representative metadata from a PySide6 deployment."""

    return {
        "CFBundleDisplayName": "wce_gui_launcher",
        "CFBundleExecutable": "wce_gui_launcher",
        "CFBundleIdentifier": "wce_gui_launcher",
        "CFBundleName": "wce_gui_launcher",
        "CFBundlePackageType": "APPL",
        "CFBundleShortVersionString": "1.0",
        "NSHighResolutionCapable": True,
    }


@pytest.mark.parametrize(
    "plist_format",
    [plistlib.FMT_XML, plistlib.FMT_BINARY],
    ids=["xml", "binary"],
)
def test_update_bundle_metadata_sets_product_identity(
    tmp_path: Path,
    original_bundle_metadata: dict[str, object],
    plist_format: plistlib.PlistFormat,
) -> None:
    info_plist = tmp_path / "Info.plist"
    info_plist.write_bytes(
        plistlib.dumps(
            original_bundle_metadata,
            fmt=plist_format,
            sort_keys=False,
        )
    )

    update_bundle_metadata(info_plist)

    updated_metadata = plistlib.loads(info_plist.read_bytes())

    for key, expected_value in BUNDLE_METADATA.items():
        assert updated_metadata[key] == expected_value


def test_update_bundle_metadata_sets_identifier_and_preserves_executable(
    tmp_path: Path,
    original_bundle_metadata: dict[str, object],
) -> None:
    info_plist = tmp_path / "Info.plist"
    info_plist.write_bytes(plistlib.dumps(original_bundle_metadata))

    update_bundle_metadata(info_plist)

    updated_metadata = plistlib.loads(info_plist.read_bytes())

    assert updated_metadata["CFBundleIdentifier"] == "com.shockingmilk.worldconstructionengine"
    assert updated_metadata["CFBundleExecutable"] == "wce_gui_launcher"
    assert updated_metadata["CFBundlePackageType"] == "APPL"
    assert updated_metadata["NSHighResolutionCapable"] is True


def test_update_bundle_metadata_preserves_existing_unrelated_values(
    tmp_path: Path,
    original_bundle_metadata: dict[str, object],
) -> None:
    info_plist = tmp_path / "Info.plist"
    info_plist.write_bytes(plistlib.dumps(original_bundle_metadata))

    update_bundle_metadata(info_plist)

    updated_metadata = plistlib.loads(info_plist.read_bytes())

    assert updated_metadata["CFBundleExecutable"] == original_bundle_metadata["CFBundleExecutable"]
    assert (
        updated_metadata["CFBundlePackageType"] == original_bundle_metadata["CFBundlePackageType"]
    )
    assert (
        updated_metadata["NSHighResolutionCapable"]
        == original_bundle_metadata["NSHighResolutionCapable"]
    )


def test_update_bundle_metadata_rejects_missing_file(
    tmp_path: Path,
) -> None:
    info_plist = tmp_path / "missing" / "Info.plist"

    with pytest.raises(FileNotFoundError):
        update_bundle_metadata(info_plist)


def test_update_bundle_metadata_rejects_invalid_plist(
    tmp_path: Path,
) -> None:
    info_plist = tmp_path / "Info.plist"
    info_plist.write_text("not a property list", encoding="utf-8")

    with pytest.raises(plistlib.InvalidFileException):
        update_bundle_metadata(info_plist)


def test_update_bundle_metadata_rejects_non_dictionary_plist(
    tmp_path: Path,
) -> None:
    info_plist = tmp_path / "Info.plist"
    info_plist.write_bytes(plistlib.dumps(["not", "a", "dictionary"]))

    with pytest.raises(ValueError, match="must contain a dictionary"):
        update_bundle_metadata(info_plist)
