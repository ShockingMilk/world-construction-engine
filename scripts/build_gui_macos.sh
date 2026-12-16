#!/usr/bin/env bash
set -euo pipefail

if [[ "$(uname -s)" != "Darwin" ]]; then
    echo "This build script must run on macOS." >&2
    exit 1
fi

PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$PROJECT_ROOT"

for command_name in python pyside6-deploy xcode-select xcrun plutil; do
    if ! command -v "$command_name" >/dev/null 2>&1; then
        echo "Required build command was not found: $command_name" >&2
        exit 1
    fi
done

if ! xcode-select -p >/dev/null 2>&1; then
    echo "Xcode Command Line Tools are required." >&2
    exit 1
fi

if ! xcrun --find dyld_info >/dev/null 2>&1; then
    echo "The macOS dyld_info utility is required for deployment." >&2
    exit 1
fi

echo "Preparing deployment configuration..."

python scripts/prepare_gui_deployment.py --platform macos

echo
echo "Building World Construction Engine..."

pyside6-deploy \
    --config-file pysidedeploy.spec \
    --force \
    --mode standalone

APP_BUNDLE="dist/World Construction Engine.app"
INFO_PLIST="$APP_BUNDLE/Contents/Info.plist"

if [[ ! -d "$APP_BUNDLE" ]]; then
    echo "Expected application bundle was not created: $APP_BUNDLE" >&2

    if [[ -d "dist" ]]; then
        find dist -maxdepth 3 -print
    fi

    exit 1
fi

if [[ ! -f "$INFO_PLIST" ]]; then
    echo "Application Info.plist was not found: $INFO_PLIST" >&2
    exit 1
fi

echo
echo "Applying application bundle metadata..."

python scripts/set_macos_bundle_metadata.py "$INFO_PLIST"

echo
echo "Validating application metadata..."

plutil -lint "$INFO_PLIST"

echo
echo "Verifying native application artifact..."

python scripts/verify_gui_artifact.py \
    --platform macos \
    --dist dist

echo
echo "macOS application bundle created:"
echo "$APP_BUNDLE"

plutil -p "$INFO_PLIST"