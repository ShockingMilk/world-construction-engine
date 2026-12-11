# Application Service Layer

## Purpose

The World Construction Engine (WCE) Application Service Layer provides a
shared interface for using the engine's capabilities.

It separates application workflows from user-interface and presentation
concerns. The command-line interface, future desktop GUI, and future API
should use the same application services rather than implementing their
own versions of construction workflows.

The application layer coordinates existing domain components. It does
not replace their responsibilities or duplicate their business logic.

## Architectural Position

The application layer sits between external interfaces and the domain
systems.

The intended architecture is:

    CLI ─────────────┐
                    │
    Desktop GUI ────┼──> Application Services
                    │          │
    API ────────────┘          │
                               v
                       Domain Components
                               │
                 ┌─────────────┼─────────────┐
                 v             v             v
             Planning     Construction    Validation
                 │             │             │
                 └─────────────┼─────────────┘
                               v
                         Storage Layer

All interfaces share application workflows and domain behavior.

An interface is responsible for presenting information and collecting
user input. Application services are responsible for coordinating the
operations required to fulfill that input.

## Core Responsibilities

The application layer provides the following services.

| Service | Responsibility |
| --- | --- |
| `WorkspaceService` | Initializes and inspects WCE workspaces. |
| `BlueprintService` | Loads and validates world blueprints. |
| `PlanningService` | Creates deterministic construction plans and analyzes blueprint changes. |
| `ConstructionService` | Imports, inspects, lists, and reconciles construction plans. |
| `TaskService` | Creates, retrieves, lists, and updates construction tasks and checkpoints. |
| `ArtifactService` | Registers, retrieves, validates, and manages artifact records. |
| `RegistryService` | Loads and validates registered tools, models, and datasets. |

These services coordinate existing domain components rather than
reimplementing their functionality.

For example, `PlanningService` delegates plan creation to the planning
system. `ConstructionService` delegates plan import and reconciliation
to `ConstructionManager`.

## Application Context

`ApplicationContext` provides the shared composition point for
application services and their dependencies.

It is responsible for:

- Receiving application settings.
- Resolving the configured storage layout.
- Constructing shared persistence components when needed.
- Providing application services.
- Ensuring related services use compatible shared dependencies.

The context uses lazy initialization where practical so that merely
creating an application context does not unnecessarily initialize
every subsystem or database.

The application context is created through
`create_application_context()`.

Interfaces should obtain services from the context instead of
constructing their own independent stores or managers.

## Dependency Ownership

The application layer preserves the existing separation of
responsibilities.

| Component | Owns |
| --- | --- |
| `TaskStore` | Persistent task records, dependencies, statuses, and checkpoints. |
| `ArtifactStore` | Artifact records, lifecycle status, validation history, and provenance. |
| `ConstructionManager` | Plan-to-task mappings, plan-to-artifact associations, and reconciliation history. |
| `StorageLayout` | Configured workspace and storage locations. |
| `ApplicationContext` | Composition and provision of shared application dependencies. |
| Application services | Coordination of user-facing application workflows. |

TaskStore and ArtifactStore may share the same SQLite database file.
They retain separate responsibilities and persistence structures.

The application context must provide the same ArtifactStore instance
to ArtifactService and ConstructionManager. This prevents application
workflows from accidentally using independent artifact-store
configurations.

Services receive their dependencies through construction or the
application context. They should not independently establish
machine-specific database paths or hidden storage locations.

## Service Design Rules

### 1. Domain logic remains in domain components

Application services coordinate existing functionality.

They should not duplicate:

- Blueprint validation rules.
- Construction planning algorithms.
- Dependency graph behavior.
- Task state transitions.
- Artifact lifecycle rules.
- Artifact association validation.
- Reconciliation logic.

When domain behavior changes, the domain component remains the
authoritative implementation.

### 2. No presentation responsibilities

Application services return structured Python objects or domain
results.

They do not format terminal output, render GUI widgets, generate
HTML responses, or depend on a particular user-interface framework.

Each interface decides how to present the returned information.

### 3. No hidden execution

Creating or inspecting a construction plan does not execute
construction work.

Importing a plan creates or reuses persistent task records. It does
not invoke a generator, AI model, external tool, or Unreal Engine.

Actual construction execution requires a separate, explicitly
designed execution layer.

### 4. Blueprint authority is preserved

Application services must not silently modify authoritative
blueprints.

Blueprint changes must remain deliberate and traceable.

Planning and change-impact analysis are read-only operations with
respect to the source blueprint.

### 5. Configured storage only

Application services must use the configured storage layout.

They must not hardcode private machine paths, user directories,
external drive identifiers, or environment-specific architecture.

### 6. Testable dependencies

Services should support dependency injection so tests can use
temporary directories, isolated SQLite databases, and controlled
domain components.

Tests must not require access to the user's live workspace or
external generation resources.

### 7. Interface independence

The application layer must not depend on:

- A desktop GUI framework.
- A web framework.
- A particular CLI implementation.
- A particular AI provider.
- A particular generation tool.
- Unreal Engine.

These systems may consume application services through their
appropriate interfaces.

## Construction Workflows

### Blueprint to construction plan

The intended workflow is:

1. Load a blueprint.
2. Validate the blueprint.
3. Generate a deterministic construction plan.
4. Return the plan to the calling interface.

This workflow does not create generated assets or execute tasks.

### Plan import

The intended workflow is:

1. Load and validate the blueprint.
2. Generate its construction plan.
3. Import the plan through ConstructionManager.
4. Reuse existing task mappings when appropriate.
5. Return the import result.

ConstructionManager remains responsible for idempotency and
persistent plan-to-task associations.

### Blueprint reconciliation

The intended workflow is:

1. Load the previous blueprint.
2. Load the proposed blueprint.
3. Generate both construction plans.
4. Analyze the change impact.
5. Reconcile the plans through ConstructionManager.
6. Return the impact report and reconciliation result.

The application service does not implement a second reconciliation
algorithm.

### Artifact management

ArtifactService coordinates artifact operations through ArtifactStore.

ConstructionManager remains responsible for associating artifacts
with construction plan versions.

Artifact ownership, provenance, lifecycle status, and validation
history remain under ArtifactStore.

## Command-Line Interface

The existing CLI is the first interface using the application
service layer.

The CLI remains the technical and automation-oriented interface.

Its responsibilities include:

- Parsing command-line arguments.
- Creating the application context.
- Calling the appropriate application service.
- Presenting results and errors.
- Returning appropriate process exit codes.

It should not become the exclusive location for application
workflows.

Existing command names and expected behavior should remain stable
unless a deliberate CLI change is approved.

## Future Desktop GUI

The desktop GUI is intended to become the primary interactive
experience for most users.

It should consume the same application services as the CLI.

The GUI must not introduce a separate implementation of blueprint
validation, construction planning, task management, artifact
management, or reconciliation.

The application layer should remain independent of the eventual
GUI framework.

Framework selection will be evaluated separately, considering:

- macOS and Windows support.
- Offline operation.
- Accessibility.
- Packaging and installation.
- Long-term maintenance.
- Integration with the Python application layer.

## Future API

The API will provide an integration boundary for external applications
and services.

It should translate requests into application-service calls and
translate structured results into API responses.

The API must not bypass application services to independently
reimplement construction workflows.

The application context should be capable of being instantiated
within an independent API process using the configured workspace
and storage settings.

Authentication, authorization, remote access, and concurrent
operation policies will be designed as part of the API milestone.

## Testing Strategy

Application service tests should verify:

- Correct dependency composition.
- Lazy initialization where applicable.
- Workspace initialization and inspection.
- Blueprint loading and validation.
- Deterministic planning delegation.
- Construction plan import and inspection.
- Blueprint change-impact analysis and reconciliation.
- Task creation, retrieval, status changes, and checkpoints.
- Artifact registration, validation, and lifecycle operations.
- Registry loading and validation.
- Error propagation and invalid input handling.
- Isolation from the live workspace during testing.

CLI tests should verify that commands use the application layer
without changing their established user-facing behavior.

Future GUI and API tests should exercise the same service contracts.

## Current Scope and Limitations

The application service layer establishes shared application
workflows. It does not yet provide:

- A desktop GUI.
- An HTTP API.
- Authentication or authorization.
- Construction generation adapters.
- An autonomous task scheduler.
- AI provider integration.
- Actual asset generation.
- Distributed execution.
- Cross-process transaction coordination.

These capabilities will be introduced through separate milestones
when their requirements and boundaries are established.

## Next Architectural Milestones

The recommended development sequence is:

1. **Project and Asset Foundation**
   - Project identity and metadata.
   - Project workspace management.
   - Asset organization and references.
   - Configurable asset storage.
   - Import and export foundations.

2. **API Stabilization**
   - Define stable application-service contracts.
   - Establish API request and response models.
   - Define error handling and validation boundaries.
   - Establish process and concurrency behavior.

3. **Desktop GUI Proof of Concept**
   - Evaluate suitable frameworks.
   - Establish navigation and workspace interaction.
   - Connect the GUI to application services.
   - Demonstrate blueprint, planning, and construction workflows.

The CLI remains available throughout these milestones as a
technical and automation interface.

## Architectural Principle

The CLI, GUI, and API are different ways of interacting with WCE.
They must not become different implementations of WCE.

**One application layer. Shared domain logic. Multiple interfaces.**
