#!/usr/bin/env bash
set -euo pipefail

if [[ "$(uname -s)" != "Darwin" ]]; then
    echo "This build script must run on macOS." >&2
    exit 1
fi

PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$PROJECT_ROOT"

if ! command -v python >/dev/null 2>&1; then
    echo "Python was not found. Activate the WCE virtual environment first." >&2
    exit 1
fi

if ! command -v pyside6-deploy >/dev/null 2>&1; then
    echo "Install the WCE GUI extra first: python -m pip install -e '.[gui]'" >&2
    exit 1
fi

if ! xcode-select -p >/dev/null 2>&1; then
    echo "Xcode Command Line Tools are required." >&2
    exit 1
fi

if ! xcrun --find dyld_info >/dev/null 2>&1; then
    echo "The macOS dyld_info utility is required for deployment." >&2
    exit 1
fi

if [[ ! -x "/usr/libexec/PlistBuddy" ]]; then
    echo "macOS PlistBuddy is required for application metadata." >&2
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

set_plist_value() {
    local key="$1"
    local value="$2"

    if /usr/libexec/PlistBuddy \
        -c "Print :${key}" \
        "$INFO_PLIST" >/dev/null 2>&1; then
        /usr/libexec/PlistBuddy \
            -c "Set :${key} ${value}" \
            "$INFO_PLIST"
    else
        /usr/libexec/PlistBuddy \
            -c "Add :${key} string ${value}" \
            "$INFO_PLIST"
    fi
}

set_plist_value "CFBundleDisplayName" "World Construction Engine"
set_plist_value "CFBundleName" "World Construction Engine"
set_plist_value "CFBundleShortVersionString" "0.1.0"
set_plist_value "CFBundleVersion" "0.1.0"

plutil -lint "$INFO_PLIST"

echo
echo "macOS application bundle created:"
echo "$APP_BUNDLE"

echo
echo "Application metadata:"
plutil -p "$INFO_PLIST"

echo
echo "Applying application bundle metadata..."

python scripts/set_macos_bundle_metadata.py "$INFO_PLIST"

echo
echo "Validating application metadata..."

plutil -lint "$INFO_PLIST"