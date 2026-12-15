# Desktop GUI Deployment

This document describes how to install, package, verify, and distribute the World Construction Engine (WCE) desktop application.

## 1. Installation

WCE supports a core installation without desktop dependencies and an optional desktop installation.

### Core installation

Install the project and its development dependencies:

```bash
python -m pip install -e ".[dev]"
```

The core installation provides the command-line interface:

```bash
wce --help
```

The desktop application remains optional. Core installations do not require PySide6.

### Desktop installation

Install the GUI extra:

```bash
python -m pip install -e ".[gui]"
```

The GUI extra requires PySide6 6.12 or newer within the supported major version:

```toml
gui = [
    "PySide6>=6.12,<7.0"
]
```

Launch the desktop application:

```bash
wce-gui
```

Alternatively:

```bash
python -m worldengine.gui
```

The GUI entry point loads PySide6 lazily. CLI help and core functionality should remain usable without the GUI dependency installed.

## 2. Deployment configuration

The canonical deployment configuration is maintained in `pyproject.toml` under:

```toml
[tool.pyside6.deploy]
title = "World Construction Engine"
input_file = "wce_gui_launcher.py"
exec_directory = "dist"
mode = "standalone"
extra_args = "--quiet --noinclude-qt-translations --disable-ccache"
```

The explicit PySide6 project source inventory is maintained under `[tool.pyside6-project]`.

This inventory ensures that the deployment process has a defined set of WCE Python source files to include.

### Dedicated launcher

The deployment uses the repository-root file `wce_gui_launcher.py`:

```python
"""Standalone entry point for the WCE desktop application."""

from __future__ import annotations

from worldengine.gui import main


if __name__ == "__main__":
    raise SystemExit(main())
```

This provides a stable application entry point instead of using the package's internal `__main__.py` directly.

### Machine-local deployment specification

PySide6 deployment uses a machine-local `pysidedeploy.spec` file.

The repository preparation script generates or normalizes this file from the canonical settings in `pyproject.toml`:

```bash
python scripts/prepare_gui_deployment.py --platform macos
```

Supported platform arguments:

- `macos`
- `windows`
- `linux`

The generated specification preserves machine-specific settings such as the Python executable, Qt modules, Qt plugins, and icon configuration.

The local specification is intentionally excluded from version control. It should not be manually maintained as a second source of truth.

## 3. Native build requirements

Build the desktop application on the operating system for which the application is being packaged.

A native build requires:

- Python 3.12 or newer.
- The WCE GUI extra.
- PySide6 deployment tooling.
- Nuitka and its required build dependencies.
- A supported native C/C++ compiler toolchain.
- The platform-specific development tools described below.

### macOS

Requirements:

- macOS.
- Xcode Command Line Tools.
- A supported Python installation.
- `dyld_info` available through the selected Xcode tools.
- The WCE GUI extra.

Install the GUI dependencies:

```bash
python -m pip install -e ".[gui]"
```

Build:

```bash
./scripts/build_gui_macos.sh
```

The expected application bundle is:

```text
dist/World Construction Engine.app
```

The build uses standalone mode and includes the Python runtime and required Qt components.

### Windows

Requirements:

- Windows.
- Python.
- The WCE GUI extra.
- Microsoft Visual C++ build tools.
- A Developer PowerShell environment with the compiler tools available on `PATH`.

Install the GUI dependencies:

```powershell
python -m pip install -e ".[gui]"
```

Build from Developer PowerShell:

```powershell
.\scripts\build_gui_windows.ps1
```

The script prepares the local deployment configuration and invokes PySide6 deployment.

Inspect the generated files under:

```text
dist/
```

### Linux

Requirements:

- A supported Linux distribution.
- Python.
- The WCE GUI extra.
- A supported C/C++ compiler toolchain.
- `readelf` and the required system development libraries.

Install the GUI dependencies:

```bash
python -m pip install -e ".[gui]"
```

Build:

```bash
./scripts/build_gui_linux.sh
```

Inspect the generated files under:

```text
dist/
```

## 4. Build configuration behavior

The deployment preparation script:

1. Reads the canonical PySide6 deployment settings from `pyproject.toml`.
2. Creates a local deployment specification if one does not exist.
3. Updates the application title, project directory, entry point, project file, and output directory.
4. Applies the selected platform's deployment options.
5. Preserves generated machine-specific configuration.

macOS builds additionally set application name, version, and GUI application mode through Nuitka's macOS options.

The build scripts invoke PySide6 deployment in standalone mode.

The `--disable-ccache` option is retained for build reliability based on the previously encountered macOS compiler-cache issue.

## 5. Package verification

Before distributing a release, run the repository checks:

```bash
pytest -q
ruff check .
ruff format --check .
git diff --check
```

Build the Python distribution:

```bash
python -m pip install --upgrade build
python -m build
```

The Python distribution and the standalone desktop application are separate deliverables.

### Verify the core installation

A clean environment should be able to install the wheel without installing PySide6:

```bash
python3.12 -m venv /tmp/wce-core-check

/tmp/wce-core-check/bin/python -m pip install --upgrade pip
/tmp/wce-core-check/bin/python -m pip install dist/*.whl

/tmp/wce-core-check/bin/python -c \
  "import importlib.util; assert importlib.util.find_spec('PySide6') is None"

/tmp/wce-core-check/bin/wce --help
/tmp/wce-core-check/bin/wce-gui --help
```

The GUI help command should not require importing Qt.

### Verify the standalone application

A successful compilation is not sufficient by itself.

Test the generated application outside the development environment:

1. Copy the generated application to a location outside the repository.
2. Launch it from a working directory unrelated to the repository.
3. Verify that it opens without the development virtual environment.
4. Confirm that the main navigation and project workflows work.
5. Confirm that application data is stored in the expected user configuration locations.
6. Inspect the generated executable and bundled libraries for the expected native architecture.

On macOS, inspect the bundle metadata:

```bash
plutil -p "dist/World Construction Engine.app/Contents/Info.plist"
```

Inspect the bundled executable:

```bash
file "dist/World Construction Engine.app/Contents/MacOS/"*
```

The product name and version should identify WCE rather than an internal Python launcher name.

## 6. Application data locations

Application configuration and user data should remain outside the installation directory.

Expected platform-specific configuration locations:

| Platform | Configuration location |
| --- | --- |
| macOS | `~/Library/Application Support/WCE` |
| Windows | `%APPDATA%/WCE` |
| Linux | `$XDG_CONFIG_HOME/WCE`, or `~/.config/WCE` when `XDG_CONFIG_HOME` is unset |

Project data should remain in user-selected project locations rather than being written into the packaged application bundle.

## 7. Continuous integration

Continuous integration should verify:

- Core tests.
- GUI tests on supported platforms.
- Ruff linting.
- Ruff formatting.
- Python package build.
- Core-only installation without PySide6.
- CLI and GUI help entry points.

Native standalone packaging should be validated on native operating-system runners.

A passing test matrix does not, by itself, establish that a distributable application bundle launches correctly on every operating system.

## 8. Licensing and third-party components

WCE is distributed under the MIT license.

The standalone application includes third-party components, including Python, PySide6, Qt, Nuitka, and other runtime dependencies.

Before distributing a packaged application:

1. Review the licenses of all bundled dependencies.
2. Include the required third-party notices and license texts.
3. Verify applicable Qt and PySide6 distribution requirements.
4. Confirm that the distribution process preserves required notices.

See `docs/third-party/licensing.md` for the project's licensing inventory.

## 9. Current release limitations

The deployment process currently focuses on producing native standalone application builds.

The following release capabilities are not yet established:

- Automated application updates.
- Platform-specific installer generation.
- macOS code signing and notarization.
- Windows code signing.
- A signed release manifest.
- A finalized custom WCE application icon.
- Automated cross-platform packaged-application launch testing.

These should be addressed before treating the desktop application as a fully production-ready public release.

## 10. Release principle

The packaged application must be independently launchable and must not depend on the source repository, the developer's virtual environment, or development-only tools.

A release should only be considered verified after its native build, clean-environment launch, core functionality, and distribution requirements have been checked.
