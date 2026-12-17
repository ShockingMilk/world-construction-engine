# Desktop GUI Deployment

## 1. Purpose

World Construction Engine (WCE) supports native desktop deployment through PySide6 and `pyside6-deploy`.

The deployment process produces platform-specific standalone application artifacts for:

- macOS
- Windows
- Linux

The goal is to provide a reproducible deployment process that produces applications users can launch without requiring a separately installed Python environment or a manually configured WCE source checkout.

Deployment is separate from the development installation. Developers should continue to use the repository's normal Python environment for development and testing.

The deployment process is responsible for:

- Validating the deployment configuration.
- Preparing a platform-specific PySide6 deployment specification.
- Building the standalone application.
- Applying application metadata where required.
- Verifying the resulting native artifact.
- Producing an artifact suitable for subsequent distribution and release validation.

This document describes the current deployment architecture and its remaining release requirements.

## 2. Deployment Architecture

WCE uses the following deployment components:

| Component | Responsibility |
| --- | --- |
| `pyproject.toml` | Canonical deployment configuration |
| `wce_gui_launcher.py` | GUI application entry point |
| `scripts/prepare_gui_deployment.py` | Validates deployment settings and prepares the deployment specification |
| `pysidedeploy.spec` | Machine-specific PySide6 deployment configuration |
| `scripts/set_macos_bundle_metadata.py` | Applies WCE metadata to the macOS application bundle |
| `scripts/verify_gui_artifact.py` | Validates the resulting native application artifact |
| `scripts/install_nuitka_dependency_walker.py` | Provisions Nuitka's Windows Dependency Walker prerequisite |
| Platform build scripts | Orchestrate platform-specific deployment |
| `.github/workflows/desktop-package.yml` | Builds native desktop artifacts on GitHub-hosted runners |

The deployment architecture deliberately separates shared validation from platform-specific build operations.

The Python deployment preparation and verification tools use the Python standard library wherever practical. This avoids requiring different executable inspection utilities on each platform.

## 3. Build Requirements

### 3.1 Shared requirements

All platform builds require:

- Python 3.12.
- The WCE GUI dependencies.
- PySide6.
- `pyside6-deploy`.
- The repository's deployment scripts.

Install the GUI dependencies from the repository root:

```bash
python -m pip install -e ".[gui]"
```

The GUI dependency group provides the PySide6 runtime and deployment tooling.

### 3.2 macOS requirements

macOS builds require:

- macOS.
- Xcode Command Line Tools.
- The Apple development utilities required by PySide6 deployment.
- `plutil`.
- `dyld_info` where required by the deployment toolchain.

Verify the Xcode Command Line Tools installation:

```bash
xcode-select -p
```

Verify the relevant utilities:

```bash
command -v plutil
command -v dyld_info
```

The macOS build produces an application bundle:

```text
dist/
└── World Construction Engine.app/
    └── Contents/
        ├── Info.plist
        └── MacOS/
            └── wce_gui_launcher
```

The exact internal bundle contents may vary with PySide6 and Nuitka versions.

### 3.3 Windows requirements

Windows builds require:

- Windows.
- Python 3.12.
- The Microsoft C/C++ build toolchain required by Nuitka.
- PySide6 deployment dependencies.
- Dependency Walker, provisioned automatically by the Windows CI workflow before packaging.

The build produces a standalone executable:

```text
dist/
└── wce_gui_launcher.exe
```

The build and verification process does not require `dumpbin.exe`.

### 3.4 Linux requirements

Linux builds require:

- A supported Linux environment.
- Python 3.12.
- A C/C++ compiler and build tools.
- The system libraries required by PySide6 and Nuitka.

The GitHub-hosted Ubuntu build installs the required system dependencies before building.

The build produces a standalone executable:

```text
dist/
└── wce_gui_launcher.bin
```

The build and verification process does not require `readelf`.

## 4. Canonical Deployment Configuration

The deployment configuration is maintained in `pyproject.toml`.

The current configuration is:

```toml
[tool.pyside6.deploy]
title = "World Construction Engine"
input_file = "wce_gui_launcher.py"
exec_directory = "dist"
mode = "standalone"
extra_args = "--quiet --noinclude-qt-translations --disable-ccache"
```

The configuration has the following responsibilities:

| Setting | Purpose |
| --- | --- |
| `title` | Application title |
| `input_file` | Python GUI launcher |
| `exec_directory` | Deployment output directory |
| `mode` | Deployment mode |
| `extra_args` | Additional deployment arguments |

The deployment process validates this configuration before starting a build.

Validation includes:

- The deployment configuration exists.
- Required settings are present and non-empty.
- The launcher exists.
- The launcher path is relative to the repository.
- The output directory is configured.
- The deployment mode is `standalone`.
- The requested deployment platform matches the host platform.

The configuration is the canonical source of deployment settings. Platform-specific scripts should not independently redefine these values.

## 5. Deployment Specification Preparation

The deployment preparation script is:

```text
scripts/prepare_gui_deployment.py
```

Its responsibilities are to:

1. Read and validate the canonical deployment settings.
2. Confirm that the requested target platform matches the host.
3. Locate or initialize the local PySide6 deployment specification.
4. Validate the required deployment specification sections.
5. Normalize the project-owned configuration values.
6. Preserve machine-specific settings generated by PySide6 deployment.

The local deployment specification is:

```text
pysidedeploy.spec
```

This file is machine-specific and is intentionally excluded from version control.

The preparation script may initialize the specification through `pyside6-deploy` when it does not already exist.

The expected specification sections include:

- `[app]`
- `[nuitka]`

The preparation process updates project-owned settings without unnecessarily discarding other values generated by the deployment tool.

The deployment is performed in standalone mode.

The `--disable-ccache` setting remains part of the configured deployment arguments to avoid depending on a locally configured compiler cache.

## 6. Platform Build Scripts

Each platform has a dedicated build script.

### 6.1 macOS

Script:

```text
scripts/build_gui_macos.sh
```

The macOS build process:

1. Confirms that the host is macOS.
2. Checks for required deployment tools.
3. Validates and prepares the deployment configuration.
4. Runs `pyside6-deploy`.
5. Confirms that the expected application bundle exists.
6. Applies WCE bundle metadata.
7. Validates the resulting `Info.plist`.
8. Runs the shared native artifact verifier.

The macOS metadata helper is:

```text
scripts/set_macos_bundle_metadata.py
```

This helper is the single source responsible for writing WCE-owned metadata into the application bundle.

The build script uses `plutil -lint` to validate the resulting property list. It does not independently write the same metadata through `PlistBuddy`.

Expected metadata includes:

| Property | Expected value |
| --- | --- |
| `CFBundleDisplayName` | `World Construction Engine` |
| `CFBundleName` | `World Construction Engine` |
| `CFBundleIdentifier` | `com.shockingmilk.worldconstructionengine` |
| `CFBundleShortVersionString` | `0.1.0` |
| `CFBundleVersion` | `0.1.0` |
| `CFBundlePackageType` | `APPL` |
| `CFBundleExecutable` | `wce_gui_launcher` |

The bundle identifier is the current WCE application identity.
It uses a ShockingMilk-based reverse-DNS-style identifier.

This identifier is an application namespace choice. It does not
imply ownership of a registered domain name.

The product name, Python distribution name, CLI command, launcher
executable, and repository name are separate identifiers.
Changing the macOS bundle identifier must not automatically rename
those other project components.

### 6.2 Windows

Script:

```text
scripts/build_gui_windows.ps1
```

The Windows build process:

1. Confirms that the host is Windows.
2. Checks for Python and PySide6 deployment tooling.
3. Validates and prepares the deployment configuration.
4. Runs `pyside6-deploy`.
5. Runs the shared native artifact verifier.
6. Confirms that Dependency Walker is available in Nuitka's expected download cache.

The verifier locates the expected executable and validates its PE header and machine architecture.

The build does not depend on Visual Studio's `dumpbin.exe` being available on the system `PATH`.

### 6.3 Linux

Script:

```text
scripts/build_gui_linux.sh
```

The Linux build process:

1. Confirms that the host is Linux.
2. Checks for Python and PySide6 deployment tooling.
3. Validates and prepares the deployment configuration.
4. Runs `pyside6-deploy`.
5. Confirms that the deployment output directory exists.
6. Runs the shared native artifact verifier.

The verifier locates the expected executable and validates its ELF header, executable permission, and machine architecture.

The build does not depend on `readelf`.

## 7. Native Artifact Verification

The shared verification script is:

```text
scripts/verify_gui_artifact.py
```

The script uses Python's standard library to inspect the native application artifact.

It supports:

- macOS application bundles.
- Windows PE executables.
- Linux ELF executables.

The verifier accepts a target platform, deployment output directory, and optional expected architecture.

### 7.1 macOS verification

The macOS verifier checks:

- The expected application bundle exists.
- The bundle contains `Contents/Info.plist`.
- The property list can be parsed.
- Required WCE metadata is present and correct.
- The configured executable exists.
- The executable contains a valid Mach-O header.
- The executable architecture matches the expected architecture.

Both thin and universal/fat Mach-O binaries are supported.

Architecture checks recognize the supported x86, x86_64, arm, and arm64 Mach-O architecture identifiers.

### 7.2 Windows verification

The Windows verifier checks:

- Exactly one expected `wce_gui_launcher.exe` artifact exists.
- The executable contains a valid DOS header.
- The PE signature is valid.
- The PE machine architecture is recognized.
- The architecture matches the expected architecture when one is specified.

Supported PE machine architectures include:

| PE machine identifier | Architecture |
| --- | --- |
| `0x014C` | x86 |
| `0x8664` | x86_64 |
| `0xAA64` | arm64 |

The verifier parses the executable header directly. It does not require `dumpbin.exe`.

### 7.3 Linux verification

The Linux verifier checks:

- Exactly one expected `wce_gui_launcher.bin` artifact exists.
- The executable has executable permissions.
- The file contains a valid ELF header.
- The ELF class and byte order are valid.
- The machine architecture is recognized.
- The architecture matches the expected architecture when one is specified.

Supported ELF machine architectures include:

| ELF machine identifier | Architecture |
| --- | --- |
| `3` | x86 |
| `40` | arm |
| `62` | x86_64 |
| `183` | arm64 |

The verifier parses the executable header directly. It does not require `readelf`.

### 7.4 Architecture normalization

The verifier normalizes common architecture names before comparing them.

This allows equivalent names such as `AMD64` and `x86_64` to be treated consistently.

The expected architecture can be supplied explicitly when a build environment needs to validate a target different from the host's default architecture.

### 7.5 Verification failures

Verification is intended to fail closed.

A missing artifact, duplicate artifact, malformed executable header, unsupported architecture, invalid bundle metadata, or architecture mismatch must cause the build to fail.

A successful deployment command alone is not sufficient evidence that a valid native application was produced.

## 8. Automated Desktop Packaging

Native desktop packaging is automated through:

```text
.github/workflows/desktop-package.yml
```

This workflow is separate from the regular CI workflow.

Before running the Windows build script, the workflow downloads the official x64 Dependency Walker archive over HTTPS, validates its contents, and installs depends.exe into Nuitka's expected cache directory. This prevents the noninteractive CI build from failing on Nuitka's first-run download prompt.

The packaging workflow builds on native GitHub-hosted runners for:

- macOS
- Windows
- Ubuntu Linux

Each platform job:

1. Checks out the repository.
2. Sets up Python 3.12.
3. Installs the GUI dependencies.
4. Installs any required platform system dependencies.
5. Runs the appropriate native build script.
6. Uploads the resulting `dist/` directory as a workflow artifact.

Artifacts are uploaded using `actions/upload-artifact@v4`.

The artifact names follow this pattern:

```text
wce-desktop-macos
wce-desktop-windows
wce-desktop-linux
```

The configured artifact retention period is 14 days.

The workflow supports:

- Pushes to `main`.
- Pull requests.
- Manual execution through `workflow_dispatch`.

The packaging workflow is intended to catch platform-specific deployment and packaging failures that ordinary unit tests cannot detect.

A successful regular CI test run does not replace a successful native packaging run.

## 9. Testing and Release Validation

### 9.1 Automated tests

Deployment preparation and artifact verification are covered by automated tests.

Relevant test modules include:

```text
tests/test_deployment_configuration.py
tests/test_deployment_verification.py
tests/test_macos_bundle_metadata.py
tests/test_dependency_walker_setup.py
```

The tests cover:

- Deployment configuration validation.
- Host platform validation.
- Deployment specification normalization.
- Missing or invalid deployment settings.
- PE header parsing.
- ELF header parsing.
- Mach-O header parsing.
- Architecture detection and mismatch handling.
- Missing and duplicate artifacts.
- macOS application bundle metadata.
- Invalid and truncated executable headers.
- Dependency Walker archive validation and cache installation.

The standard project verification commands remain:

```bash
pytest -q
ruff check .
ruff format --check .
git diff --check
```

### 9.2 Native packaging tests

Native packaging should be validated through the desktop packaging workflow.

The macOS build can also be run locally:

```bash
./scripts/build_gui_macos.sh
```

The Windows build can be run locally:

```powershell
.\scripts\build_gui_windows.ps1
```

The Linux build can be run locally:

```bash
./scripts/build_gui_linux.sh
```

The output of each build must pass the shared artifact verification step.

### 9.3 Physical application testing

A successful package build does not prove that the application launches correctly on every supported operating system.

The following physical validation remains necessary:

- Launch the macOS application outside the repository.
- Confirm that the application does not depend on the developer's active virtual environment.
- Confirm that the application can create and open WCE projects.
- Confirm that project-local and external asset workflows function.
- Confirm that the application can close and reopen without corrupting project data.
- Test the Windows application on a native Windows system.
- Test the Linux application on a supported native Linux system.

The macOS application has already been built and physically smoke-tested on Apple Silicon.

Physical Windows and Linux testing is deferred. Native CI packaging remains required in the meantime.

## 10. Known Release Limitations

The deployment pipeline establishes repeatable native packaging and artifact verification. It does not yet constitute a complete public distribution and release-signing system.

The following items remain release requirements.

### 10.1 Bundle identifier and future changes

The current macOS bundle identifier is:

`com.shockingmilk.worldconstructionengine`

The identifier is configured by:

`scripts/set_macos_bundle_metadata.py`

The metadata helper is the authoritative source for WCE-owned
macOS application metadata.

If the identifier needs to change in the future:

1. Choose the replacement identifier.
2. Update `CFBundleIdentifier` in `BUNDLE_METADATA`.
3. Update the expected identifier in
   `tests/test_macos_bundle_metadata.py`.
4. Update this document and any release configuration that
   explicitly references the identifier.
5. Rebuild the macOS application.
6. Run the macOS bundle metadata and artifact verification tests.
7. Inspect the generated `Contents/Info.plist`.
8. Test application startup and persistence behavior.

Do not change the following names merely because the bundle
identifier changes:

- Product name: `World Construction Engine`
- Repository: `ShockingMilk/world-construction-engine`
- Python distribution: `world-construction-engine`
- CLI command: `wce`
- GUI launcher: `wce_gui_launcher`

#### Migration considerations

Changing the bundle identifier after an application has been
distributed can cause macOS and related services to treat the
new application identity as a different application.

Before distributing an identifier change, evaluate:

- Existing application preferences and configuration.
- Application Support and other per-application storage.
- Sandbox containers, if sandboxing is introduced.
- Keychain entries associated with the application.
- Code-signing identity and provisioning relationships.
- Installer, update, and application replacement behavior.
- Any integrations that use the bundle identifier.

If existing user data must survive the transition, implement and
test an explicit migration strategy before distributing the
new identity.

The current application is not assumed to have a public,
established user-data migration obligation. These precautions
are intended to prevent avoidable compatibility problems later.

### 10.2 Application icon

A finalized WCE application icon has not yet been integrated.

The application identity and bundle metadata are configured
independently of the icon.

Icon work should provide the appropriate platform assets and
formats, including:

- macOS `.icns` application icon.
- Windows `.ico` executable icon.
- Linux desktop icon assets where applicable.

The icon should be integrated through the native deployment
configuration and verified in the resulting artifacts.

The icon must not become a dependency of the core package or CLI.

### 10.3 Code signing and notarization

macOS code signing and notarization are not yet configured.

A release pipeline must define:

- Developer signing identity.
- Secure certificate handling.
- Signing and verification steps.
- Notarization submission.
- Notarization status validation.
- Stapling and final validation.

Signing credentials must not be committed to the repository.

### 10.4 Windows signing

Windows code signing is not yet configured.

A public release pipeline should define certificate management and executable signing.

### 10.5 Clean-machine validation

Native packaging and header verification do not guarantee that every runtime dependency is correctly bundled.

Clean-machine launch testing remains necessary before public release.

## 11. Future Deployment Integration

Desktop deployment is one part of the broader WCE architecture.

The application is intended to become the central authoring and management environment for structured worldbuilding projects.

Future deployment-related work may include:

- Visual previews of generated assets.
- Blueprint and concept-art thumbnail galleries.
- Generated image and Unreal Engine output management.
- Application update and release management.
- Improved project recovery and diagnostics.
- Installer and distribution packaging.
- Release signing and notarization.

These capabilities should build on the existing project, asset, and provenance architecture rather than introducing a separate deployment-only data model.

## 12. Completion Criteria

The desktop deployment milestone is considered complete when:

- Deployment settings are validated from the canonical project configuration.
- Platform-specific build scripts work through a shared preparation process.
- Native artifacts are checked by the shared verifier.
- macOS, Windows, and Linux native packaging jobs pass in CI.
- The macOS application has been physically smoke-tested.
- Deployment documentation accurately describes the build and verification process.
- Remaining public-release requirements are documented.

Physical Windows and Linux launch testing remains a deferred validation task, not a reason to block completion of the automated packaging milestone.

Physical Windows and Linux launch testing remains a deferred
validation task, not a reason to block completion of the
automated packaging milestone.

Stage 6 completion establishes a tested and documented desktop
application and repeatable native packaging process.

Public distribution is a separate release-readiness milestone.
It requires the remaining icon integration, platform signing,
macOS notarization, clean-machine validation, and any applicable
licensing and distribution review.
