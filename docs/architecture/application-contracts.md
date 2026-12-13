# Application Contract Foundations

## 1. Purpose

This document defines the shared contract conventions for the World
Construction Engine (WCE) application layer.

The purpose is to provide stable, transport-independent types for
application operations before introducing an HTTP API or desktop GUI.

The application layer must remain usable by the CLI, GUI, and API
without duplicating domain behavior or depending on a presentation
framework.

## 2. Scope

The contract foundation provides:

- A shared Pydantic v2 base model.
- Consistent JSON-compatible serialization.
- Immutable workspace and project context values.
- A centralized application error hierarchy.
- Stable error codes and resource metadata.
- Typed response contracts for core application services.
- Typed response contracts for persistence-backed services.
- Adapters that preserve existing service behavior.

The contract layer is additive. It does not replace the underlying
application services or require existing callers to migrate.

## 3. Contract Models

`ContractModel` is the shared base class for application request and
response models.

It establishes these conventions:

- Unknown fields are rejected.
- String values are stripped of surrounding whitespace.
- Model fields cannot be reassigned after construction.
- `to_dict()` returns JSON-compatible values.
- `to_json()` returns a JSON representation.

Pydantic v2 remains the validation implementation.

### 3.1 Immutability

Contract models provide shallow model immutability.

Normal field reassignment is prohibited after model construction.

Nested dictionaries and lists are not recursively frozen. Callers
must treat nested contract data as read-only and should create updated
model instances rather than mutating nested values.

This distinction is intentional and must not be represented as deep
immutability.

### 3.2 Serialization

Use `to_dict()` when an application interface needs a
JSON-compatible dictionary.

Use `to_json()` when a serialized JSON string is required.

The default serialization includes optional fields, including fields
whose values are `None`.

`exclude_unset=True` is available when an interface needs to preserve
the distinction between omitted fields and fields explicitly supplied
by a caller.

`exclude_none=True` omits fields whose values are `None`.

Serialization must not expose database connections, store objects,
filesystem handles, internal exceptions, or other implementation
details.

Nested tuples are represented as JSON arrays.

Paths and other supported non-JSON Python values are converted using
Pydantic's JSON serialization mode.

## 4. Context Contracts

### 4.1 WorkspaceContext

`WorkspaceContext` identifies the resolved WCE workspace root.

It is an immutable value passed between application operations when
workspace scope needs to be explicit.

### 4.2 ProjectContext

`ProjectContext` identifies:

- The workspace.
- The project ID.
- The resolved project directory.

A project context is a snapshot of identity and location. It does not
guarantee that the project still exists, remains registered, or is
available.

Operations must verify current state through the appropriate
application services and stores.

### 4.3 Security boundary

Contexts are not authorization credentials.

A caller must not gain access to a project merely by constructing a
`ProjectContext`.

Authentication, authorization, and access policy remain separate
concerns for the future API and any other untrusted interface.

The application layer is responsible for resolving contexts from
trusted WCE configuration and project registration data.

## 5. Application Errors

The shared error hierarchy is defined in
`worldengine.application.errors`.

| Error | Default code | Intended meaning |
| --- | --- | --- |
| `WCEApplicationError` | `application_error` | General application failure. |
| `ApplicationValidationError` | `validation_error` | Invalid application input. |
| `ResourceNotFoundError` | `not_found` | Requested resource does not exist. |
| `ResourceConflictError` | `conflict` | Operation conflicts with current state. |
| `ApplicationContextError` | `context_error` | Required application context cannot be used. |
| `StorageError` | `storage_error` | Managed filesystem operation failed. |
| `PersistenceError` | `persistence_error` | Persistent record operation failed. |
| `ApplicationOperationError` | `operation_error` | Other controlled application failure. |

Each error exposes:

- `code`
- `message`
- `resource_type`
- `resource_id`
- `details`

`to_dict()` returns these fields in a stable representation.

Error codes are application-level identifiers. They do not encode HTTP
status codes or depend on a particular API framework.

### 5.1 Exception chaining

When an application service translates a lower-level exception, it
must preserve the original exception through Python exception
chaining:

```python
try:
    ...
except OSError as exc:
    raise StorageError("Unable to access managed storage.") from exc
```

Do not expose raw SQL statements, stack traces, credentials, private
machine paths, or sensitive filesystem details in public error
messages.

Detailed internal diagnostics should be handled through appropriate
logging and diagnostic facilities.

### 5.2 Adapter exception behavior

Contract adapters delegate operations to existing application
services.

Adapters must preserve the exception behavior of those services.

They must not silently:

- Catch and suppress service exceptions.
- Replace exception types.
- Convert exceptions into successful response objects.
- Discard the original exception instance.
- Change persistence or filesystem failure behavior.

A future API boundary may translate application exceptions into
transport-level error responses. That translation belongs outside
the contract adapters.

## 6. Application Service Adapter Coverage

The current contract adapter surface is:

| Application service | Contract adapter |
| --- | --- |
| `WorkspaceService` | `WorkspaceContractAdapter` |
| `BlueprintService` | `BlueprintContractAdapter` |
| `PlanningService` | `PlanningContractAdapter` |
| `ConstructionService` | `ConstructionContractAdapter` |
| `TaskService` | `TaskContractAdapter` |
| `ArtifactService` | `ArtifactContractAdapter` |
| `ProjectService` | `ProjectContractAdapter` |
| `AssetService` | `AssetContractAdapter` |
| `ProjectTransferService` | `ProjectTransferContractAdapter` |

The adapters expose typed results for their documented operations.

The underlying services remain authoritative for business behavior,
domain validation, persistence, and filesystem operations.

The adapter surface is intentionally not a replacement for every
internal helper or lower-level method on every service.

An operation should not be described as contract-covered merely
because its underlying result happens to be JSON-serializable.

### 6.1 Workspace and blueprint operations

Workspace operations expose initialization and hardware inspection
results.

Blueprint operations expose validated blueprint documents and
summary metadata.

The blueprint domain model remains authoritative for blueprint
validation.

### 6.2 Planning and construction operations

Planning operations expose construction plans and change-impact
reports.

Construction operations expose typed plan import, task listing,
plan inspection, and reconciliation results.

The adapter does not duplicate planning or reconciliation rules.

The construction service remains responsible for orchestration and
persistent task/artifact relationships.

### 6.3 Persistence-backed operations

Task contracts represent persistent task and checkpoint data.

Artifact contracts represent artifact metadata, lifecycle state,
validation results, and validation history.

Project contracts represent registration metadata and project
inspection results.

Asset contracts represent project-scoped asset metadata and
integrity verification.

Transfer contracts represent successful archive export and import
results.

ProjectTransferService remains authoritative for archive validation,
asset integrity, identity checks, installation, and rollback behavior.

The adapters do not weaken those guarantees.

## 7. Registry Service Boundary

`RegistryService` is currently a configuration-loading service.

It loads and validates the configured third-party tool, model, and
dataset registry documents.

Its current return values are `RegistryDocument` domain/configuration
models, not application response contracts.

This is a deliberate boundary.

The registry is currently consumed as validated application
configuration. It is not yet defined as a stable application-facing
resource API.

Consequently:

- No `RegistryContractAdapter` is currently provided.
- `RegistryDocument` and `RegistryEntry` remain authoritative for
  registry validation.
- Existing registry loading behavior remains unchanged.
- Registry models are not represented as part of the exported
  `ContractModel` response surface.

If a future GUI or API exposes registry operations as user-facing
resources, dedicated request and response contracts must be
introduced before that interface is treated as stable.

This avoids coupling the current configuration representation to
future external API requirements.

## 8. Compatibility Strategy

The existing application services remain available to current
callers.

The contract migration is additive.

The contract layer must not:

- Change existing service method signatures.
- Change existing service return types.
- Change CLI command behavior or output.
- Modify SQLite schemas.
- Change persistence formats.
- Duplicate domain validation.
- Introduce a second persistence implementation.
- Bypass existing project and workspace boundaries.

Where an existing method must remain compatible, a new typed
entrypoint or adapter should be preferred over an unnecessary
breaking change.

Existing service exceptions remain authoritative.

## 9. Persistence and Transaction Boundaries

SQLite provides transactional guarantees within an individual
database transaction.

Filesystem operations and writes to separate databases cannot be
made globally atomic through a normal SQLite transaction.

Project update, asset deletion, and project import therefore use
compensating rollback where necessary.

A process crash or a second failure during compensation can still
require manual reconciliation.

The implementation does not claim distributed transactions,
distributed locking, or crash-proof atomicity across all resources.

The contract layer does not introduce a transaction coordinator or
change these persistence guarantees.

## 10. Testing and Verification

The contract verification suite covers:

- Exported contract models inheriting from `ContractModel`.
- Strict rejection of unknown fields.
- Top-level model immutability.
- The documented shallow immutability behavior of nested values.
- JSON-compatible serialization.
- Nested contract JSON round trips.
- Optional field exclusion behavior.
- Adapter exception propagation.
- Registry service configuration-loading behavior.

The existing service contract suites continue to cover adapter
operation results and their integration with the underlying
application services.

The existing application, CLI, persistence, project, asset, and
transfer tests remain part of the compatibility verification.

The complete repository test suite must pass before this milestone
is considered verified.

## 11. Non-goals

This contract milestone does not introduce:

- An HTTP API framework.
- API authentication or authorization.
- GUI-specific models.
- New SQLite schemas.
- Cross-database transactions.
- Distributed locking.
- Guaranteed cross-process atomicity across filesystems and databases.
- New project or asset lifecycle rules.
- Remote storage providers.
- Registry API contracts.
- Automatic exception-to-HTTP translation.

Those concerns remain separate architectural decisions.

## 12. Stage 6 Completion Criteria

Stage 6 is ready for completion when:

1. Contract verification tests pass.
2. Existing core contract tests pass.
3. Existing persistence contract tests pass.
4. The complete repository test suite passes.
5. Ruff linting passes.
6. Ruff formatting verification passes.
7. `git diff --check` passes.
8. The contract documentation reflects the implemented boundaries.
9. No existing service, CLI, or persistence compatibility regression
   is introduced.
10. Changes are committed and pushed after local verification.
