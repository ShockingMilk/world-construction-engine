"""Apply WCE product metadata to a macOS application bundle."""

from __future__ import annotations

import argparse
import plistlib
import sys
from pathlib import Path

BUNDLE_METADATA = {
    "CFBundleDisplayName": "World Construction Engine",
    "CFBundleName": "World Construction Engine",
    "CFBundleIdentifier": "com.shockingmilk.worldconstructionengine",
    "CFBundleShortVersionString": "0.1.0",
    "CFBundleVersion": "0.1.0",
}


def update_bundle_metadata(info_plist: Path) -> None:
    """Apply WCE-owned product metadata while preserving deployment metadata."""

    if not info_plist.is_file():
        raise FileNotFoundError(f"Application Info.plist not found: {info_plist}")

    original_data = info_plist.read_bytes()
    bundle_data = plistlib.loads(original_data)

    if not isinstance(bundle_data, dict):
        raise ValueError("Application Info.plist must contain a dictionary.")

    bundle_data.update(BUNDLE_METADATA)

    plist_format = (
        plistlib.FMT_BINARY if original_data.startswith(b"bplist00") else plistlib.FMT_XML
    )

    updated_data = plistlib.dumps(
        bundle_data,
        fmt=plist_format,
        sort_keys=False,
    )

    temporary_path = info_plist.with_name(info_plist.name + ".tmp")

    try:
        temporary_path.write_bytes(updated_data)
        temporary_path.replace(info_plist)
    finally:
        temporary_path.unlink(missing_ok=True)


def build_parser() -> argparse.ArgumentParser:
    """Build command-line arguments."""

    parser = argparse.ArgumentParser(
        description="Apply WCE product metadata to a macOS application bundle."
    )
    parser.add_argument(
        "info_plist",
        type=Path,
        help="Path to the application's Info.plist.",
    )
    return parser


def main() -> int:
    """Apply bundle metadata from the command line."""

    arguments = build_parser().parse_args()

    try:
        update_bundle_metadata(arguments.info_plist)
    except (OSError, plistlib.InvalidFileException, ValueError) as exc:
        print(f"WCE bundle metadata update failed: {exc}", file=sys.stderr)
        return 1

    print(f"Updated application metadata: {arguments.info_plist}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
