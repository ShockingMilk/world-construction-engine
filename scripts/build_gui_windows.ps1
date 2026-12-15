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

    if (-not (Get-Command dumpbin.exe -ErrorAction SilentlyContinue)) {
        throw @"
The Microsoft Visual C++ build tools are required.
Open a Developer PowerShell or run the appropriate vcvarsall.bat
so dumpbin.exe and the compiler are available on PATH.
"@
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

    $Executables = @(
        Get-ChildItem `
            -Path "dist" `
            -Filter "wce_gui_launcher.exe" `
            -File `
            -Recurse `
            -ErrorAction SilentlyContinue
    )

    if ($Executables.Count -ne 1) {
        throw "Expected exactly one dist/wce_gui_launcher.exe deployment artifact; found $($Executables.Count)."
    }

    $Executable = $Executables[0]

    Write-Host ""
    Write-Host "Validating Windows executable..."

    $Headers = & dumpbin.exe /headers $Executable.FullName

    if ($LASTEXITCODE -ne 0) {
        throw "dumpbin could not inspect the generated executable."
    }

    if (-not ($Headers | Select-String -Pattern "machine \(")) {
        throw "The generated file does not appear to contain valid Windows executable headers."
    }

    Write-Host ""
    Write-Host "Windows deployment completed."
    Write-Host "Executable: $($Executable.FullName)"
    Write-Host "Standalone directory: $($Executable.DirectoryName)"
}
finally {
    Pop-Location
}
