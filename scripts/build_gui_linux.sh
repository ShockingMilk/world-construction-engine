#!/usr/bin/env bash
set -euo pipefail

if [[ "$(uname -s)" != "Linux" ]]; then
    echo "This build script must run on Linux." >&2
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

if ! command -v readelf >/dev/null 2>&1; then
    echo "The readelf utility is required for deployment." >&2
    exit 1
fi

echo "Preparing deployment configuration..."
python scripts/prepare_gui_deployment.py --platform linux

echo
echo "Building World Construction Engine..."
pyside6-deploy \
    --config-file pysidedeploy.spec \
    --force \
    --mode standalone

EXECUTABLES=()

while IFS= read -r -d '' executable; do
    EXECUTABLES+=("$executable")
done < <(
    find dist -type f -name "wce_gui_launcher.bin" -print0 2>/dev/null
)

if [[ "${#EXECUTABLES[@]}" -ne 1 ]]; then
    echo "Expected exactly one dist/wce_gui_launcher.bin deployment artifact; found ${#EXECUTABLES[@]}." >&2
    exit 1
fi

EXECUTABLE="${EXECUTABLES[0]}"

echo
echo "Validating Linux executable..."
readelf -h "$EXECUTABLE" >/dev/null
readelf -d "$EXECUTABLE" >/dev/null

echo
echo "Linux deployment completed."
echo "Executable: $EXECUTABLE"
echo "Standalone directory: $(dirname "$EXECUTABLE")"
