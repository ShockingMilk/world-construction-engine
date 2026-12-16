$ErrorActionPreference = "Stop"

$ProjectRoot = Split-Path -Parent $PSScriptRoot
Push-Location $ProjectRoot

try {
    if (-not (Get-Command python -ErrorAction SilentlyContinue)) {
        throw "Python was not found. Activate the WCE virtual environment first."
    }

    if (-not (Get-Command pyside6-deploy -ErrorAction SilentlyContinue)) {
        throw "Install the WCE GUI extra first: python -m pip install -e '.[gui]'"
    }

    Write-Host "Preparing deployment configuration..."

    python scripts/prepare_gui_deployment.py --platform windows

    if ($LASTEXITCODE -ne 0) {
        throw "Unable to prepare the PySide6 deployment configuration."
    }

    Write-Host ""
    Write-Host "Building World Construction Engine..."

    pyside6-deploy `
        --config-file pysidedeploy.spec `
        --force `
        --mode standalone

    if ($LASTEXITCODE -ne 0) {
        throw "PySide6 deployment failed."
    }

    Write-Host ""
    Write-Host "Verifying native application artifact..."

    python scripts/verify_gui_artifact.py --platform windows --dist dist

    if ($LASTEXITCODE -ne 0) {
        throw "Windows deployment artifact verification failed."
    }

    Write-Host ""
    Write-Host "Windows deployment completed."
}
finally {
    Pop-Location
}