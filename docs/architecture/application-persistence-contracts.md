# Application Persistence Contracts

## Purpose

Persistence contracts provide a stable typed application boundary for
WCE operations backed by SQLite databases and project filesystems.

They complement the shared contracts and core service contracts.
They do not replace domain models, persistence stores, or existing
application service implementations.

## Scope

This stage covers five existing application service areas:

- TaskService
- ArtifactService
- ProjectService
- AssetService
- ProjectTransferService

Each service receives a corresponding contract adapter.

## Architecture

The intended call path is:

    CLI / GUI / API
          |
          v
    Contract Adapter
          |
          v
    Existing Application Service
          |
          v
    Domain Store / Filesystem

Adapters translate existing service results into immutable,
JSON-compatible contract models.

They do not duplicate persistence logic or domain validation.

## Task contracts

Task contracts represent:

- Persistent task records.
- Task listings.
- Task dependencies.
- Checkpoints.
- Latest checkpoint retrieval.

Task status transitions and dependency enforcement remain owned by
TaskStore.

## Artifact contracts

Artifact contracts represent:

- Artifact metadata and provenance.
- Artifact listings.
- Validation results and issues.
- Persisted validation history.
- Lifecycle status changes.

ArtifactStore remains authoritative for artifact identity, status
transitions, validation history, and provenance.

Validation does not automatically approve an artifact.

## Project contracts

Project contracts represent:

- Project metadata.
- Project listings.
- Project inspection.
- Project manifest data.
- Creation, opening, updates, validation, and registration removal.

Project identity and manifest validation remain owned by the project
domain and ProjectStore.

Removing a registration does not delete project files.

## Asset contracts

Asset contracts represent:

- Project-scoped asset metadata.
- Asset listings.
- Asset availability.
- Integrity verification.
- Metadata updates and artifact associations.

AssetCatalog remains authoritative for asset metadata.
ProjectStorageService remains responsible for managed file storage.

Asset records remain distinct from artifact provenance records.

## Transfer contracts

Transfer contracts represent:

- Exported archive locations.
- Imported project metadata.
- The storage mode selected for an import.

ProjectTransferService remains authoritative for archive validation,
asset integrity, identity checks, installation, and rollback behavior.

The adapter does not reinterpret or weaken transfer validation.

## Compatibility

This layer preserves existing service method signatures and return
types.

The adapters do not:

- Modify SQLite schemas.
- Change transaction boundaries.
- Change filesystem installation behavior.
- Introduce a second persistence implementation.
- Catch and reinterpret domain or storage exceptions.
- Change CLI output or command behavior.

Existing services remain available to current callers.

## Serialization

All public contract models inherit ContractModel.

They provide:

- Strict rejection of unknown fields.
- Frozen top-level model fields.
- JSON-compatible `to_dict()` output.
- JSON serialization through `to_json()`.

Mutable nested values should be treated as immutable by consumers.

## Error behavior

Adapters allow existing service exceptions to propagate unchanged.

Examples include:

- KeyError for unknown records.
- ValueError for invalid transitions or inputs.
- FileNotFoundError for unavailable files or projects.
- FileExistsError for destinations that must not be overwritten.
- Persistence and filesystem exceptions raised by underlying services.

A future API boundary may translate these exceptions into stable
transport-level error responses without changing this application
contract layer.

## Non-goals

This stage does not introduce:

- New persistence behavior.
- Cross-database transactions.
- Distributed locking.
- Cross-process concurrency guarantees.
- New project or asset lifecycle rules.
- Remote storage providers.
- API authentication or authorization.

Those concerns remain separate architectural decisions.
