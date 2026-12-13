# World Construction Engine — Project Status

**Project:** World Construction Engine (WCE)  
**Repository:** `ShockingMilk/world-construction-engine`  
**Development foundation:** `ShockingMilk/project-foundation`  
**Status document:** Current development checkpoint  
**Last checkpoint:** 2026-12-12

---

## 1. Project Purpose

World Construction Engine (WCE) is a reusable, AI-assisted construction platform designed to transform structured specifications into coherent, validated, and usable digital worlds.

WCE is being developed independently of any single game engine or creative project.

Its initial proving grounds are:

- Yenutilasin Interactive — fantasy world construction and interactive experiences.
- Starfleet Command — science-fiction simulation and interactive experiences.

The long-term goal is to provide a reusable foundation for constructing environments, geography, structures, characters, civilizations, and other interconnected world components.

**Guiding principle: Blueprint in. World built.**

## 2. Engineering Priorities

Development must preserve the following priorities:

1. Accuracy and architectural consistency.
2. Data integrity and preservation of existing project information.
3. Security and safe handling of files, paths, and external resources.
4. Testability and reliable error handling.
5. Modularity and maintainability.
6. Documentation and usability.
7. Performance and development speed.

Development speed must not come at the expense of correctness.

WCE should remain:

- Local-first and offline-capable wherever practical.
- Independent of individual AI providers and generation frameworks.
- Independent of Unreal Engine or another specific rendering engine.
- Configurable rather than tied to private machine architecture.
- Modular, with clear responsibility boundaries.
- Portable across supported development platforms.
- Explicit about operations that can modify authoritative project data.

AI and automated systems may propose changes, but must not silently override authoritative blueprints or approved project specifications.

## 3. Current Architecture

### 3.1 Core construction workflow

The foundational architecture is:

1. Blueprint — authoritative project specifications.
2. Planning — deterministic construction plans.
3. ConstructionManager — plan reconciliation and task/artifact associations.
4. TaskStore — persistent task state, dependencies, and checkpoints.
5. ArtifactStore — artifact ownership, provenance, lifecycle, and validation history.
6. Future execution adapters — controlled construction and generation.
7. Future integrations — GUI, API, specialized tools, and Unreal Engine.

The current implementation establishes planning, persistence, reconciliation, and artifact management foundations.

It does not yet provide autonomous world generation or actual construction execution.

### 3.2 Application interfaces

The approved interface architecture is:

- GUI: primary interactive experience.
- CLI: technical and automation companion.
- API: integration boundary for other applications.

All interfaces must use the shared application service layer.

They must not implement separate versions of construction planning, validation, reconciliation, task management, or artifact management.

The eventual GUI framework has not been selected.

### 3.3 Project and workspace separation

The engine workspace owns operational state:

- SQLite databases.
- Task and construction state.
- Application configuration.
- Logs and temporary operational files.

A WCE project owns its portable project data:

- Project identity and metadata.
- Authoritative blueprints.
- Project documentation.
- Asset catalog and managed assets.
- Relationships to construction plans and outputs.

A single WCE installation should be capable of managing multiple independent projects.

Project identity must remain stable when a project is moved or renamed.

### 3.4 Asset and artifact responsibilities

The Asset Library and ArtifactStore are separate systems.

Asset Library responsibilities:

- User-facing asset catalog.
- Imported and reference files.
- Searchable metadata and tags.
- File location and integrity information.
- Optional references to construction artifacts.

ArtifactStore responsibilities:

- Construction artifact ownership.
- Source fingerprints.
- Provenance.
- Lifecycle status.
- Validation history.

An asset may reference an artifact, but the two records must not duplicate each other's responsibilities.

### 3.5 Project-scoped construction plans

Project-managed construction plans use project-qualified identity.

Legacy plans created without a project retain their previous identity behavior.

Construction reconciliation must not cross project boundaries.

Existing plan, task, artifact, checkpoint, and reconciliation history must be preserved during migrations.

## 4. Completed Milestones

The following milestones have been implemented and pushed to GitHub.

### 4.1 Durable Construction Orchestration and Reconciliation

- [x] Persistent construction plans.
- [x] Plan-to-task mappings.
- [x] Idempotent plan imports.
- [x] Change impact analysis.
- [x] Plan reconciliation.
- [x] Task reuse and new task creation.
- [x] Dependency and checkpoint preservation.
- [x] Reconciliation history.
- [x] Database migration support.
- [x] Multi-generation artifact reconciliation.
- [x] Preservation of artifact ownership and provenance.

### 4.2 Artifact Lifecycle and Provenance

- [x] Artifact registration.
- [x] Artifact retrieval and listing.
- [x] Lifecycle state management.
- [x] Validation history.
- [x] Provenance preservation.
- [x] Plan-to-artifact associations.
- [x] Artifact compatibility checks.
- [x] Stale artifact handling.
- [x] A-to-B-to-C artifact reuse verification.

### 4.3 Shared Application Service Layer

- [x] ApplicationContext.
- [x] Shared service composition.
- [x] WorkspaceService.
- [x] BlueprintService.
- [x] PlanningService.
- [x] ConstructionService.
- [x] TaskService.
- [x] ArtifactService.
- [x] RegistryService.
- [x] CLI refactored to use application services.
- [x] Shared database and dependency composition.

### 4.4 Project and Asset Foundation

- [x] Project manifest and metadata models.
- [x] Project registration store.
- [x] Project creation and inspection services.
- [x] Asset catalog.
- [x] Asset metadata and tags.
- [x] Project-local asset storage foundation.
- [x] Configurable external storage foundation.
- [x] Asset integrity verification.
- [x] Optional artifact references.
- [x] Application service integration.

### 4.5 Project-Scoped Construction Plans

- [x] Optional project identity in construction plans.
- [x] Project-qualified plan IDs.
- [x] Backward-compatible legacy plan IDs.
- [x] Database migration for project identity.
- [x] Project identity in task payloads.
- [x] Project-aware task reuse.
- [x] Cross-project reconciliation protection.
- [x] Application service support.
- [x] Migration and isolation tests.

### 4.6 Project Import and Export

**Status:** Complete, tested, documented, committed, and pushed.

The project transfer implementation supports portable project archives with identity preservation, asset integrity verification, safe extraction, collision prevention, and project-local or external asset storage.

Implemented functionality:

- [x] ZIP-based project archive.
- [x] Versioned transfer index.
- [x] Project manifest transfer.
- [x] Blueprint directory transfer.
- [x] Optional documentation transfer.
- [x] Asset catalog export.
- [x] Asset file export.
- [x] Asset SHA-256 and size verification.
- [x] Project identity preservation.
- [x] Asset identity and metadata preservation.
- [x] Project-local asset restoration.
- [x] External managed-storage imports.
- [x] Existing project registration collision protection.
- [x] Asset ID collision preflight.
- [x] Create-only project registration during import.
- [x] Catalog import rollback handling.
- [x] Compensating cleanup for failed imports.
- [x] Safe archive path validation.
- [x] Duplicate archive entry detection.
- [x] Symbolic-link and special-file rejection.
- [x] Archive resource and compression limits.
- [x] Manifest and archive membership validation.
- [x] External destination validation.
- [x] Failure-recovery tests.
- [x] Architecture documentation updated.

**Verification checkpoint — 2026-12-12**

The user confirmed the following local results:

```text
164 tests passed
Ruff checks: passed
Git checks: passed
Changes: committed and pushed
```

The implementation and associated hardening changes are on GitHub.

The transfer implementation uses coordinated validation and compensating rollback across the project registration and asset catalog boundaries. These operations should not be described as one atomic cross-service database transaction.

## 5. Next Milestone — API Stabilization

**Status:** Not started.

Purpose: establish stable application-service contracts before adding additional interfaces.

The shared application service layer is the foundation for the CLI, future GUI, and API. Stabilizing its contracts now reduces the risk of duplicating business logic or exposing unstable internal implementation details.

### 5.1 Initial review

Begin by inspecting:

- `src/worldengine/application/`
- `src/worldengine/projects/`
- `src/worldengine/assets/`
- `src/worldengine/construction/`
- `src/worldengine/tasks/`
- `src/worldengine/artifacts/`
- Relevant models and service tests.
- Application architecture documentation.

Inspect the actual current repository before proposing changes.

### 5.2 Expected work

- [ ] Review existing application service boundaries.
- [ ] Identify unstable or inconsistent method signatures.
- [ ] Establish consistent request and response models.
- [ ] Define error and validation boundaries.
- [ ] Review database transaction and concurrency expectations.
- [ ] Define project and workspace context handling.
- [ ] Establish an API boundary that does not bypass application services.
- [ ] Prepare the application layer for independent API process use.
- [ ] Add contract and integration tests.
- [ ] Update architecture documentation.

The API framework and transport design should be evaluated rather than assumed.

### 5.3 Important design constraints

API stabilization must not:

- Duplicate existing application-service business logic.
- Introduce API-specific versions of project or asset operations.
- Couple the core application layer to a particular HTTP framework.
- Expose internal database implementation details as public contracts.
- Weaken project isolation or workspace boundaries.
- Introduce breaking changes without a compatibility plan.

The application service layer should remain usable by the CLI, GUI, and future API independently.

## 6. Later Milestones

The following are future areas, not part of the immediate milestone.

### 6.1 Desktop GUI Proof of Concept

**Status:** Not started.

The GUI is intended to become the primary interactive experience for WCE.

Approved direction:

- Desktop-first.
- macOS and Windows support.
- Accessible and understandable to non-developers.
- Progressive disclosure of advanced functionality.
- Visual feedback and meaningful error messages.
- Undo/history where appropriate.
- Portable project handling.
- Shared application services.
- No duplicate business logic.

Potential navigation:

- Worlds
- Blueprints
- Asset Library
- Construction
- AI Studio
- Settings

Framework selection remains open.

Evaluate:

- macOS and Windows compatibility.
- Offline operation.
- Accessibility.
- Packaging and distribution.
- Long-term maintenance.
- Integration with the Python application layer.
- Performance on the available development hardware.

A GUI proof of concept should demonstrate real application-service workflows rather than becoming a disconnected mockup.

### 6.2 Later Development Areas

These are future areas, not part of the immediate milestones:

- Specialized builder interfaces.
- Tool adapters.
- AI model adapters.
- Controlled generation execution.
- Output normalization.
- Automated validation and refinement.
- Parallel task execution.
- Unreal Engine integration.
- Yenutilasin Interactive integration.
- Starfleet Command integration.
- Advanced simulation and procedural generation.

## 7. Development Environment and Constraints

The current primary development environment is an Apple Silicon MacBook Pro.

Known development hardware:

- MacBook Pro M1, 2020.
- 16 GB unified memory.
- 8-core CPU and GPU.
- ARM64 macOS.
- Metal support.

The heavier generation and Unreal Engine environment is expected to use a separate Windows workstation.

Do not select hardware-dependent models, generation frameworks, or external storage configurations until the relevant hardware and storage specifications have been reviewed.

WCE should remain lightweight and usable for core development on the existing Mac.

## 8. Development Standards

Use `ShockingMilk/project-foundation` as the shared development standard.

Important expectations:

- Modular, responsibility-based architecture.
- Configuration separated from implementation.
- No hardcoded private machine paths or infrastructure.
- Lean repository organization.
- Tests mirroring source responsibilities.
- Documentation maintained alongside implementation.
- Generated files and runtime state kept out of source control.
- Explicit error handling.
- Backward-compatible migrations where practical.
- No silent data loss or destructive fallback behavior.

For implementation work:

1. Inspect current source before proposing changes.
2. Review relevant tests and architecture documents.
3. Identify compatibility and migration implications.
4. Design a coordinated implementation batch.
5. Provide complete contents of changed and new files.
6. Include tests and documentation.
7. Have the user run verification locally.
8. Resolve failures before declaring completion.
9. Update this document after the milestone is committed and pushed.

## 9. Verification Standards

The standard local verification commands are:

```bash
pytest -q
ruff check .
ruff format --check .
git diff --check
git status --short
```

Additional verification commands should be included when the milestone requires them.

Never report tests or checks as passing without actual test output supplied by the user or otherwise directly verified.

Distinguish between:

- Implemented.
- Locally tested.
- Confirmed passing.
- Committed.
- Pushed.
- Documented.

These are separate states.

## 10. Conversation Continuity

This repository is the authoritative project record.

Conversation summaries are supplementary context and must not override current source code, tests, or committed architecture documentation.

At the beginning of a new development conversation:

1. Read this document.
2. Read `docs/development/continuation-guide.md`.
3. Review `ShockingMilk/project-foundation`.
4. Read relevant architecture documentation.
5. Inspect the current implementation and tests for the active milestone.
6. Confirm the actual repository state before continuing.

At the end of a development milestone:

1. Confirm the final test and quality-check results.
2. Confirm the user has committed and pushed the changes.
3. Update this document.
4. Update relevant architecture documents.
5. Record outstanding risks and the next milestone.
6. Provide a concise continuation prompt for the next conversation.

## 11. Current Next Action

Begin API Stabilization.

Start with a source and architecture review of the existing application service layer.

Prioritize:

1. Consistent service contracts.
2. Request and response model boundaries.
3. Error handling and validation conventions.
4. Project and workspace context.
5. Database transaction and concurrency expectations.
6. API independence from the core application implementation.

Do not begin GUI framework implementation or API transport implementation until the service contract review has established the appropriate boundaries.

The completed Project Import and Export milestone provides the project portability foundation needed by future interfaces. API Stabilization is the next step toward making those capabilities safely accessible to the GUI and external integrations.
