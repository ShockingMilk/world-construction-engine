# World Construction Engine

**Blueprint in. World built.**

World Construction Engine (WCE) is a reusable, blueprint-driven
construction platform designed to transform structured specifications
into coherent, validated, and usable digital worlds.

WCE is intended to support the construction of environments,
geography, structures, characters, civilizations, and other
interconnected world components.

The engine is developed independently of any single game engine
or creative project.

## Project Goals

WCE aims to provide:

- **Blueprint-driven construction:** Structured blueprints define
  intended worlds and remain the authoritative source of truth.
- **Reusable construction systems:** Shared capabilities support
  multiple independent projects.
- **Specialized generation:** Construction domains can use tools
  and models suited to their particular tasks.
- **Dependency awareness:** Changes identify which generated
  components need reconsideration or rebuilding.
- **Validation:** Outputs must satisfy defined requirements before
  they are accepted.
- **Traceability:** Artifacts retain information about their inputs,
  tools, models, versions, and modifications.
- **Resumability:** Construction supports checkpoints and recovery.
- **Local-first operation:** Core functionality remains usable
  locally, with offline operation wherever practical.
- **Provider independence:** Models, tools, and external services
  can be replaced without redesigning the platform.

## Core Design Principles

### 1. Blueprints are authoritative

Blueprints define the intended specifications of a world.

AI systems and generation tools may propose improvements or
identify inconsistencies, but they must not silently override
established requirements or project canon.

### 2. Structured data comes first

Generated content must become usable project data, not merely
attractive visual output.

Visual representations must remain connected to the underlying
structured information.

### 3. Specialized tools do specialized work

WCE should reuse suitable existing tools wherever practical.

Its responsibility is to coordinate tools, manage inputs and
outputs, maintain consistency, and validate results.

### 4. Construction is dependency-aware

World components are interconnected.

Changing a mountain range may affect rivers, climate, ecosystems,
roads, settlements, and trade routes.

WCE should identify these relationships and selectively rebuild
affected components.

### 5. Generation must be traceable

Artifacts should retain relevant provenance, including source
blueprints, generation tools, model versions, inputs, dependencies,
creation history, and validation results.

### 6. Autonomy should be earned

Increasingly autonomous construction should follow demonstrated
reliability.

Human review and approval remain important when changes affect
established specifications or interconnected components.

## Current Architecture

WCE is organized around modular responsibilities.

| Component | Responsibility |
| --- | --- |
| Blueprint System | Stores and validates authoritative specifications. |
| Construction Manager | Coordinates construction plans and tasks. |
| Planning Services | Creates deterministic construction plans. |
| Artifact Manager | Tracks generated artifacts and lifecycle state. |
| Project Services | Manages project identity and metadata. |
| Asset Services | Manages asset metadata, storage, and integrity. |
| Project Transfer | Imports and exports portable project archives. |
| Registry Services | Tracks tools, models, and datasets. |
| Validation System | Checks outputs against defined requirements. |
| Storage System | Separates operational state from construction data. |

The application layer provides shared services to the CLI and GUI.
Interfaces must not duplicate domain or persistence business logic.

## Current Desktop Workflows

The optional PySide6 desktop application provides:

- **Overview:** Workspace and configuration information.
- **Worlds:** Create, open, inspect, and manage projects.
- **Blueprints:** Discover, validate, and preview construction plans.
- **Asset Library:** Import, organize, inspect, and verify assets.
- **Construction:** Import plans, inspect tasks and artifacts,
  update task status, and reconcile blueprint versions.
- **Settings:** Inspect resolved configuration and storage locations.
- **Project Transfer:** Export and import portable project archives.

The desktop interface uses one shared ApplicationContext and
existing application service contracts.

The GUI remains optional. Core and CLI installations do not
require PySide6.

## Technology

| Area | Technology |
| --- | --- |
| Primary language | Python |
| Python version | Python 3.12+ |
| Configuration | YAML and JSON |
| Operational database | SQLite |
| Data validation | Pydantic |
| Desktop interface | PySide6 / Qt Widgets |
| Testing | pytest |
| Code quality | Ruff |
| Packaging | Python wheels and source distributions |
| Desktop deployment | pyside6-deploy |
| Version control | Git |

Unreal Engine is not a foundational dependency. However, a
functional Unreal Engine integration is a required future
milestone. WCE is intended to provide structured project data,
blueprints, assets, and construction outputs to an Unreal
integration pipeline.

## Getting Started

### Requirements

- Python 3.12 or later.
- Git.
- macOS, Windows, or Linux.
- A terminal or command-line environment.

### 1. Clone the repository

```bash
git clone https://github.com/ShockingMilk/world-construction-engine.git
cd world-construction-engine
```

### 2. Create a virtual environment

macOS and Linux:

```bash
python3.12 -m venv .venv
source .venv/bin/activate
```

Windows PowerShell:

```powershell
py -3.12 -m venv .venv
.venv\Scripts\Activate.ps1
```

### 3. Install the core application

```bash
python -m pip install --upgrade pip
python -m pip install -e ".[dev]"
```

### 4. Initialize and inspect the workspace

```bash
wce init
wce inspect
```

### 5. Validate the example blueprint

```bash
wce validate-blueprint examples/blueprints/minimal-world.yaml
```

### 6. Check registered resources

```bash
wce registry-check
```

## Installing the Desktop Application

The desktop interface is an optional dependency.

With the virtual environment activated:

```bash
python -m pip install -e ".[gui]"
```

For desktop development and testing:

```bash
python -m pip install -e ".[dev,gui]"
```

Launch the application:

```bash
wce-gui
```

Alternatively:

```bash
python -m worldengine.gui
```

The GUI supports an explicit configuration file:

```bash
wce-gui --config /path/to/config.yaml
```

The `WCE_CONFIG` environment variable is also supported.

The GUI uses stable per-user configuration locations and does not
depend on the current working directory for its default settings.

See:

- `docs/architecture/desktop-gui-architecture.md`
- `docs/architecture/desktop-gui-workflows.md`
- `docs/architecture/desktop-gui-deployment.md`

### Building a standalone desktop application

WCE supports native standalone desktop builds on macOS, Windows, and Linux.

Build on the target operating system using its native compiler and development tools.

**macOS**

```bash
./scripts/build_gui_macos.sh
```

**Windows**

Run from Developer PowerShell:

```powershell
.\scripts\build_gui_windows.ps1
```

**Linux**

```bash
./scripts/build_gui_linux.sh
```

The deployment configuration is maintained in `pyproject.toml`. A machine-local `pysidedeploy.spec` file is generated automatically during deployment preparation.

The standalone build includes the Python runtime and required application dependencies.

For platform prerequisites, deployment configuration, verification procedures, and current release limitations, see [Desktop GUI Deployment](docs/architecture/desktop-gui-deployment.md).

## Storage Strategy

WCE separates operational state from bulk construction data.

Internal workspace storage is intended for:

- Configuration.
- Task and project metadata.
- Operational databases.
- Checkpoints.
- Logs and lightweight operational information.

The data workspace is intended for:

- Reference material.
- Models and supporting resources.
- Generated assets.
- Textures and large files.
- Construction caches and intermediate outputs.

External storage can be configured for bulk data.

When configured external storage is unavailable, WCE should report
the problem rather than silently redirecting bulk data to internal
storage.

## Current CLI Capabilities

| Command | Purpose |
| --- | --- |
| `wce init` | Initializes the WCE workspace. |
| `wce inspect` | Displays system and workspace information. |
| `wce validate-blueprint` | Validates a world blueprint. |
| `wce registry-check` | Validates registered tools, models, and datasets. |
| `wce tasks create` | Creates a construction task. |
| `wce tasks list` | Lists recorded tasks. |
| `wce tasks status` | Updates or displays task status. |

Task records provide persistent tracking, dependency checks,
status transitions, and checkpoint support.

They do not yet constitute a fully autonomous construction
scheduler or generation pipeline.

## Development Roadmap

### Foundation and application services

- [x] Initial Python package structure.
- [x] Workspace initialization.
- [x] Internal and external storage foundations.
- [x] Blueprint loading and validation.
- [x] Tool, model, and dataset registries.
- [x] Persistent task management.
- [x] Dependency-aware task execution checks.
- [x] Checkpoint foundations.
- [x] Initial CLI.
- [x] Shared application context and service layer.
- [x] Stable application contracts.
- [x] Project and asset foundations.
- [x] Project import and export.
- [x] Asset integrity verification.
- [x] Project-scoped construction plans.
- [x] Construction reconciliation and artifact lifecycle.

### Desktop application

### Desktop application

- [x] PySide6 desktop application shell.
- [x] Project and blueprint workflows.
- [x] Asset Library.
- [x] Construction Workbench.
- [x] Project Transfer.
- [x] Accessibility and keyboard navigation.
- [x] Operational Settings and lazy initialization.
- [x] Cross-platform CI and native desktop packaging.
- [x] Deployment verification and documentation.
- [x] macOS application identity configuration.
- [x] Stage 6 desktop implementation and verification.
- [ ] Public distribution: signing, notarization, icon polish,
      and clean-machine validation.

### Construction execution

- [ ] Construction execution pipeline.
- [ ] Formal dependency graph and execution scheduling.
- [ ] Specialized builder interfaces.
- [ ] Tool adapter architecture.
- [ ] Model adapter architecture.
- [ ] Output normalization.
- [ ] Automated validation and refinement.
- [ ] Controlled parallel execution.
- [ ] Construction recovery and resumption.

### Unreal Engine integration

- [ ] Unreal Engine integration pipeline (required).
- [ ] WCE project and blueprint data mapping.
- [ ] Asset and metadata transfer.
- [ ] Generated world and environment construction.
- [ ] Character and other structured content integration.
- [ ] Output validation and provenance preservation.
- [ ] Unreal-side preview and synchronization workflows.

### Project integration and advanced capabilities

- [ ] Shared blueprint conventions.
- [ ] Project-specific construction profiles.
- [ ] Increased autonomous construction.
- [ ] Cross-domain consistency checking.
- [ ] Resource and performance optimization.

Roadmap items represent intended work, not existing functionality.

## Testing and Quality

Run the complete test suite:

```bash
pytest -q
```

Run Ruff:

```bash
ruff check .
```

Check formatting:

```bash
ruff format --check .
```

Check patch whitespace:

```bash
git diff --check
```

The GitHub Actions workflow verifies core and GUI installations
on Windows, macOS, and Linux, and builds the Python package.

## Third-Party Tools and Licensing

WCE integrates with external software, models, datasets, and
creative resources.

Their licenses and attribution requirements must be respected.

Before adopting an external resource, evaluate its license,
permitted use, redistribution requirements, attribution,
platform compatibility, and maintenance.

Relevant policies:

- `docs/third-party/attribution-policy.md`
- `docs/third-party/licensing.md`

PySide6 is distributed under LGPLv3/GPLv3 community terms or
commercial Qt licensing. Desktop redistribution requires a
separate review of the actual Qt components and third-party
libraries included in the packaged application.

## Repository Structure

The repository follows a modular, responsibility-oriented
organization.

Operational files, generated content, local configuration,
deployment state, and large external resources should not be
committed to the source repository.

## Project Philosophy

WCE is intended to make complex world construction more
manageable, repeatable, and accessible.

The goal is not simply to generate a world that looks convincing.

The goal is to construct a world whose components are coherent,
interconnected, traceable, validated, and usable by the projects
that depend on them.

**Blueprint in. World built.**

## License

World Construction Engine software is distributed under the
license identified in `LICENSE-MIT`.

Original written documentation covered by the project's
Creative Commons terms is identified in
`LICENSE-CC-BY-4.0.md`.

Third-party resources retain their own applicable licenses.
