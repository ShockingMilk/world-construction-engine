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

echo "Preparing deployment configuration..."

python scripts/prepare_gui_deployment.py --platform linux

echo
echo "Building World Construction Engine..."

pyside6-deploy \
    --config-file pysidedeploy.spec \
    --force \
    --mode standalone

if [[ ! -d "dist" ]]; then
    echo "Deployment output directory was not created: dist" >&2
    exit 1
fi

echo
echo "Verifying native application artifact..."

python scripts/verify_gui_artifact.py \
    --platform linux \
    --dist dist

echo
echo "Linux deployment completed."