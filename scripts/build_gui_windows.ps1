$ErrorActionPreference = "Stop"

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

pyside6-deploy src/worldengine/gui/__main__.py --init
if ($LASTEXITCODE -ne 0) {
    throw "Unable to initialize the PySide6 deployment configuration."
}

pyside6-deploy -c pysidedeploy.spec --force --mode standalone
if ($LASTEXITCODE -ne 0) {
    throw "PySide6 deployment failed."
}

Write-Host ""
Write-Host "Deployment completed. Inspect the generated dist/ directory."
