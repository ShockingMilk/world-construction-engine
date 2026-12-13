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

## SQLite transaction discipline

SQLite-backed stores use transaction-scoped connections with a bounded
30-second busy timeout.

Write operations acquire a write reservation with `BEGIN IMMEDIATE`
before reading state that will govern a mutation. This serializes
competing writers at the database level and avoids making lifecycle or
read-modify-write decisions from stale state.

The policy is applied to:

- Task creation, task status transitions, and checkpoint creation.
- Artifact registration, lifecycle transitions, and validation history.
- Asset insertion, metadata updates, record deletion, and catalog import.
- Project registration, create-only registration, and registration
  removal.

Read-only operations continue to use ordinary read transactions.

The timeout is bounded. If a competing process holds a conflicting
write transaction longer than the configured wait, SQLite can still
raise a lock-related operational error. The timeout is not a distributed
lock and does not guarantee that a write will eventually succeed.

## Task contracts

Task contracts represent:

- Persistent task records.
- Task listings.
- Task dependencies.
- Checkpoints.
- Latest checkpoint retrieval.

Task status transitions and dependency enforcement remain owned by
TaskStore.

Task write transactions reserve the database before reading task state
used to validate a transition or dependency operation.

## Artifact contracts

Artifact contracts represent:

- Artifact metadata and provenance.
- Artifact listings.
- Validation results and issues.
- Persisted validation history.
- Lifecycle status changes.

ArtifactStore remains authoritative for artifact identity, status
transitions, validation history, and provenance.

Artifact status transitions read the current status after acquiring a
write reservation. Validation performs its artifact lookup, type check,
payload validation, validation-history insert, and lifecycle update
within one write transaction.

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

ProjectStore uses serialized write transactions for registration and
removal. `register_new` remains insert-only and relies on the project ID
primary key as the final duplicate-registration guard.

Removing a registration does not delete project files.

Project manifest updates and registry updates span the filesystem and
SQLite. If registry update fails after the manifest is written, the
application service attempts to restore the original manifest. This is
compensating rollback, not a globally atomic transaction. If restoration
also fails, manual reconciliation is required.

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

Asset metadata updates acquire the write reservation before reading the
existing row. This keeps concurrent partial updates from overwriting
one another with stale values.

Asset catalog import performs duplicate-ID checks and inserts within
one write transaction. The asset ID primary key remains the final
duplicate guard.

When deleting a managed asset, AssetService first renames the file to a
unique tombstone in the same directory. It then removes the catalog row.
If catalog removal fails, the service attempts to restore the original
filename. After successful catalog removal, it attempts to unlink the
tombstone.

A failed tombstone cleanup can leave an orphaned file for later cleanup.
The catalog will not intentionally retain a record pointing to a file
that was already deleted.

## Transfer contracts

Transfer contracts represent:

- Exported archive locations.
- Imported project metadata.
- The storage mode selected for an import.

ProjectTransferService remains authoritative for archive validation,
asset integrity, identity checks, installation, and rollback behavior.

Import retains staging and compensating rollback across project files,
external assets, project registration, and the asset catalog.

Export writes to a unique temporary file and publishes with a create-only
hard link. Competing exports cannot replace one another's destination.
The destination filesystem must support hard links for this publication
strategy; unsupported filesystems fail safely without overwriting.

The adapter does not reinterpret or weaken transfer validation.

## Cross-resource limitations

SQLite can provide transactional guarantees within one database
connection. It cannot make a filesystem operation and writes to
separate SQLite databases globally atomic.

Project update, asset deletion, and project import therefore use
compensating rollback where necessary. A process crash or a second
failure during compensation can still require manual reconciliation.

The implementation does not claim distributed transactions,
distributed locking, or crash-proof atomicity across all resources.

## Compatibility

This layer preserves existing service method signatures and return
types.

The adapters do not:

- Modify SQLite schemas.
- Change persistence formats.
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

- New SQLite schemas.
- Cross-database transactions.
- Distributed locking.
- Guaranteed cross-process atomicity across filesystems and databases.
- New project or asset lifecycle rules.
- Remote storage providers.
- API authentication or authorization.

Those concerns remain separate architectural decisions.
