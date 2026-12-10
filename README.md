# World Construction Engine

**Blueprint in. World built.**

World Construction Engine (WCE) is a reusable, AI-assisted construction platform designed to transform structured specifications into coherent, validated, and usable digital worlds.

WCE is intended to support the construction of environments, geography, structures, characters, civilizations, and other interconnected world components. It combines deterministic systems, specialized generation tools, AI-assisted workflows, and validation to turn creative specifications into structured project assets.

The engine is being developed independently of any single game engine or creative project.

## Project Goals

WCE aims to provide:

- **Blueprint-driven construction:** Structured blueprints define the intended world and remain the authoritative source of truth.
- **Reusable construction systems:** Shared capabilities can support multiple independent projects.
- **Specialized generation:** Different construction domains can use tools and models suited to their particular tasks.
- **Dependency awareness:** Changes to specifications should identify which generated components need to be reconsidered or rebuilt.
- **Validation:** Generated outputs must satisfy defined requirements before being accepted.
- **Traceability:** Generated assets should retain information about their inputs, tools, models, versions, and modifications.
- **Resumability:** Construction should support checkpoints and recovery rather than requiring entire workflows to restart.
- **Local-first operation:** Core functionality should remain usable locally, with offline operation supported wherever practical.
- **Provider independence:** AI models, generation tools, and external services should be replaceable without redesigning the entire platform.

## Initial Proving Grounds

WCE is being designed as an independent platform, with two initial projects serving as proving grounds.

### Yenutilasin Interactive

A fantasy setting and interactive world-building project.

Potential construction domains include:

- Planetary and regional geography.
- Terrain, climate, and ecosystems.
- Settlements, architecture, and infrastructure.
- Flora, fauna, and inhabitants.
- Characters, cultures, histories, and relationships.
- World lore and narrative continuity.

### Starfleet Command

A science-fiction simulation and interactive experience.

Potential construction domains include:

- Planets, star systems, and celestial environments.
- Starships, stations, and interiors.
- Species, characters, and civilizations.
- Technology, infrastructure, and equipment.
- Political relationships, histories, and events.
- Simulation-ready environments and assets.

These projects will help demonstrate that WCE can support substantially different creative and technical requirements without becoming tied to either project's implementation.

## Core Design Principles

### 1. Blueprints are authoritative

Blueprints define the intended specifications of a world.

AI systems and generation tools may propose improvements or identify inconsistencies, but they must not silently override established requirements or project canon.

Changes to authoritative specifications must be deliberate and traceable.

### 2. Structured data comes first

Generated content must become usable project data, not merely attractive visual output.

For example, a generated settlement should eventually have structured information describing its location, dimensions, buildings, population, resources, and relationships to its surrounding environment.

Visual representations are important, but they must remain connected to the underlying data.

### 3. Specialized tools do specialized work

WCE should reuse existing open-source and freely available tools wherever practical.

The platform's primary responsibility is to coordinate those tools, manage their inputs and outputs, maintain consistency, and validate results.

It should not reinvent capabilities that suitable existing tools already provide.

### 4. Construction is dependency-aware

World components are interconnected.

Changing a mountain range may affect rivers, climate, ecosystems, roads, settlements, and trade routes.

WCE should identify these relationships and selectively rebuild affected components rather than regenerate an entire world unnecessarily.

### 5. Generation must be traceable

Generated artifacts should retain relevant provenance, including:

- Source blueprint and specification references.
- Generation tool and version.
- Model and model version, where applicable.
- Input parameters and dependencies.
- Creation and modification history.
- Validation results.
- Approval status.

### 6. Autonomy should be earned

WCE should progressively support increasingly autonomous construction as reliability improves.

Human review and approval should remain available at important decision points, particularly when changes affect established specifications or interconnected systems.

## Conceptual Construction Workflow

The intended construction lifecycle is:

1. **Interpret:** Read and validate the project blueprint.
2. **Plan:** Identify required components, tasks, and dependencies.
3. **Generate:** Assign work to appropriate construction tools and specialized workers.
4. **Validate:** Check generated results against their specifications.
5. **Refine:** Correct failures and regenerate affected components.
6. **Integrate:** Assemble accepted outputs into the project.
7. **Checkpoint:** Preserve progress, metadata, and recovery information.

This workflow is an architectural direction. The initial implementation provides foundational workspace, blueprint, registry, and task-management capabilities; it does not yet implement the complete autonomous construction lifecycle.

## Initial Architecture

WCE is being developed around several responsibilities.

| Component | Responsibility |
| --- | --- |
| Blueprint System | Stores and validates authoritative project specifications. |
| Construction Manager | Coordinates construction tasks and their execution. |
| Dependency Manager | Tracks prerequisites and relationships between components. |
| Specialized Builders | Handle specific construction domains. |
| Tool and Model Registry | Tracks available tools, models, and datasets. |
| Artifact Manager | Organizes generated outputs and their metadata. |
| Provenance System | Records how outputs were produced and modified. |
| Validation System | Checks outputs against defined requirements. |
| Storage System | Manages operational state and construction assets. |

The architecture is intentionally modular. Responsibilities should remain separated so that individual systems can evolve without requiring a redesign of the entire engine.

## Technology Direction

The initial implementation emphasizes a lightweight Python foundation.

| Area | Initial Direction |
| --- | --- |
| Primary language | Python |
| Python version | Python 3.12 |
| Configuration | YAML and JSON |
| Operational database | SQLite |
| Testing | pytest |
| Code quality | Ruff |
| Version control | Git |
| Initial development platform | macOS |
| Future construction platform | Windows workstation |
| Potential 3D integration | Unreal Engine |

Unreal Engine is a potential downstream integration target, not a foundational dependency. WCE's blueprints, construction plans, and core data models should remain independent of any particular rendering or simulation engine.

Specific AI models, generation frameworks, and hardware-dependent pipelines will be evaluated as development progresses.

## Development Environment

WCE is currently being developed on an Apple Silicon Mac.

The initial environment is intended to support:

- Python development and testing.
- Blueprint processing.
- Construction planning.
- Task and dependency management.
- Registry management.
- Documentation and validation.
- Lightweight procedural experiments.

More demanding generation workloads and Unreal Engine integration will be evaluated on a separate Windows workstation.

Large models, generated assets, and other storage-intensive resources should be kept separate from the core operational environment.

## Storage Strategy

WCE separates operational state from bulk construction data.

The internal workspace is intended for:

- Configuration.
- Task records.
- Operational databases.
- Checkpoints and metadata.
- Logs and other lightweight operational information.

The data workspace is intended for:

- Reference material.
- Models and supporting resources.
- Generated assets.
- Textures and other large files.
- Construction caches and intermediate outputs.

External storage can be configured for bulk data.

When external storage is configured but unavailable, WCE should report the problem rather than silently redirecting bulk data to internal storage.

This helps prevent unexpected disk consumption and keeps operational state independent of large asset collections.

## Getting Started

### Requirements

- Python 3.12.
- Git.
- macOS, Linux, or Windows.
- A terminal or command-line environment.

### 1. Clone the repository

```bash
git clone https://github.com/ShockingMilk/world-construction-engine.git
cd world-construction-engine
```

### 2. Create a virtual environment

```bash
python3.12 -m venv .venv
```

### 3. Activate the environment

macOS and Linux:

```bash
source .venv/bin/activate
```

Windows PowerShell:

```powershell
.venv\Scripts\Activate.ps1
```

### 4. Install the project

```bash
python -m pip install --upgrade pip
python -m pip install -e ".[dev]"
```

### 5. Initialize the workspace

```bash
wce init
```

### 6. Inspect the environment

```bash
wce inspect
```

### 7. Validate the example blueprint

```bash
wce validate-blueprint examples/blueprints/minimal-world.yaml
```

### 8. Check registered resources

```bash
wce registry-check
```

## Current CLI Capabilities

The initial command-line interface provides the following operations.

| Command | Purpose |
| --- | --- |
| `wce init` | Initializes the WCE workspace. |
| `wce inspect` | Displays detected system and workspace information. |
| `wce validate-blueprint` | Validates a world blueprint. |
| `wce registry-check` | Validates registered tools, models, and datasets. |
| `wce tasks create` | Creates a construction task. |
| `wce tasks list` | Lists recorded tasks. |
| `wce tasks status` | Updates or displays task status. |

Example:

```bash
wce tasks create "Initial world planning"
wce tasks list
```

Task records currently provide persistent task tracking, dependency checks, status transitions, and checkpoint support.

They do not yet constitute a fully automated construction scheduler or generation pipeline.

## Example Blueprint

A minimal example blueprint is available at:

`examples/blueprints/minimal-world.yaml`

It demonstrates the initial blueprint structure, including:

- Schema version.
- World identifier and name.
- Measurement units.
- Regional definitions.
- Basic physical properties.
- Metadata.

Blueprint schemas will expand as additional construction domains are implemented.

## Development Roadmap

Development will proceed incrementally, prioritizing a reliable reusable foundation before introducing complex generation pipelines.

### Foundation

- [x] Initial Python package structure.
- [x] Workspace initialization.
- [x] Internal and external storage foundations.
- [x] Blueprint loading and validation.
- [x] Tool, model, and dataset registries.
- [x] Persistent task management.
- [x] Dependency-aware task execution checks.
- [x] Checkpoint foundations.
- [x] Initial command-line interface.
- [x] Initial automated test suite.

### Construction Management

- [ ] Construction plan generation.
- [ ] Formal dependency graph.
- [ ] Construction artifact records.
- [ ] Generation provenance.
- [ ] Validation contracts.
- [ ] Change impact analysis.
- [ ] Selective regeneration.
- [ ] Construction recovery and resumption.

### Generation Infrastructure

- [ ] Specialized builder interfaces.
- [ ] Tool adapter architecture.
- [ ] Model adapter architecture.
- [ ] Generation pipeline management.
- [ ] Output normalization.
- [ ] Automated validation and refinement.
- [ ] Parallel task execution.

### Project Integration

- [ ] Yenutilasin Interactive integration.
- [ ] Starfleet Command integration.
- [ ] Shared blueprint conventions.
- [ ] Project-specific construction profiles.
- [ ] Unreal Engine integration.
- [ ] Import and export workflows.

### Advanced Capabilities

- [ ] Increased autonomous construction.
- [ ] Cross-domain consistency checking.
- [ ] Advanced simulation integration.
- [ ] Resource and performance optimization.
- [ ] Distributed construction workloads, if justified.

Roadmap items represent intended development work, not promises of existing functionality.

## Testing and Quality

Testing is an important part of WCE development.

The project uses pytest for automated testing and Ruff for code quality.

Run the test suite:

```bash
pytest
```

Run Ruff:

```bash
ruff check .
```

Check formatting:

```bash
ruff format --check .
```

New functionality should include tests covering expected behavior, invalid inputs, error handling, and relevant edge cases.

## Third-Party Tools, Models, and Licensing

WCE is intended to integrate with existing software, models, datasets, and other external resources.

Their licensing and attribution requirements must be respected.

Before adopting an external resource, evaluate:

- License and permitted use.
- Attribution requirements.
- Commercial-use restrictions, if relevant.
- Redistribution requirements.
- Model and dataset usage restrictions.
- Hardware and platform requirements.
- Offline availability.
- Maintenance and project health.

Third-party resources should be documented in the appropriate registries and supporting documentation.

Relevant project policies:

- `docs/third-party/attribution-policy.md`
- `docs/third-party/licensing.md`

## Repository Structure

The repository follows a modular, responsibility-oriented organization.

The initial structure is expected to evolve as the engine develops, but should remain lean and avoid unnecessary empty directories or premature abstractions.

Operational files, generated content, local configuration, and large external resources should not be committed to the source repository.

## Project Philosophy

WCE is intended to make complex world construction more manageable, repeatable, and accessible.

It should combine the strengths of existing tools and specialized AI systems without making any one provider or generation framework indispensable.

The goal is not simply to generate a world that looks convincing.

The goal is to construct a world whose components are coherent, interconnected, traceable, validated, and usable by the projects that depend on it.

**Blueprint in. World built.**

## License

World Construction Engine repository materials are distributed under the license identified in the repository's `LICENSE` file.

Documentation covered by the project's Creative Commons attribution terms is identified in `LICENSE-CC-BY-4.0.md`.

Third-party tools, models, datasets, and other incorporated resources retain their own applicable licenses and terms.
