#!/usr/bin/env bash
set -euo pipefail

if [[ "$(uname -s)" != "Darwin" ]]; then
    echo "This build script must run on macOS." >&2
    exit 1
fi

PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$PROJECT_ROOT"

MAIN_FILE="src/worldengine/gui/__main__.py"
DEPLOY_CONFIG="pysidedeploy.spec"

if [[ ! -f "$MAIN_FILE" ]]; then
    echo "GUI entry point not found: $MAIN_FILE" >&2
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

echo "Initializing PySide6 deployment configuration..."
pyside6-deploy --init

if [[ ! -f "$DEPLOY_CONFIG" ]]; then
    echo "Deployment initialization did not create $DEPLOY_CONFIG." >&2
    echo "Check the [tool.pyside6.deploy] configuration in pyproject.toml." >&2
    exit 1
fi

echo "Building World Construction Engine..."
pyside6-deploy \
    --config-file "$DEPLOY_CONFIG" \
    --force \
    --mode standalone

echo
echo "Deployment command completed."

if [[ -d "dist" ]]; then
    find dist -maxdepth 2 -print
else
    echo "WARNING: Expected dist/ directory was not found." >&2
    exit 1
fi
