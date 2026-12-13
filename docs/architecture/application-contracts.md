# Application Contract Foundations

## Purpose

This document defines the shared contract conventions for the World
Construction Engine (WCE) application layer.

The purpose is to provide stable, transport-independent types for
application operations before introducing an HTTP API or desktop GUI.

The application layer must remain usable by the CLI, GUI, and API
without duplicating domain behavior or depending on a presentation
framework.

## Scope

The initial contract foundation provides:

- A shared Pydantic v2 base model.
- Consistent JSON-compatible serialization.
- Immutable workspace and project context values.
- A centralized application error hierarchy.
- Stable error codes and resource metadata.

This foundation does not yet replace existing service method signatures.
Service-specific request and response models will be introduced as
the relevant service contracts are stabilized.

## Contract Models

`ContractModel` is the shared base class for future application
request and response models.

It establishes these conventions:

- Unknown fields are rejected.
- String values are stripped of surrounding whitespace.
- Model fields cannot be reassigned after construction.
- `to_dict()` returns JSON-compatible values.
- `to_json()` returns a JSON representation.

Pydantic v2 remains the validation implementation.

The base model provides shallow model immutability. Nested dictionaries
and lists are not recursively frozen. Callers should treat contract
values as read-only and should create updated model instances rather
than mutating nested data.

### Serialization

Use `to_dict()` when an application interface needs a JSON-compatible
dictionary.

Use `to_json()` when a serialized JSON string is required.

The default serialization includes optional fields, including fields
whose values are `None`.

`exclude_unset=True` is available when an interface needs to preserve
the distinction between omitted fields and fields explicitly supplied
by a caller.

Serialization must not expose database connections, store objects,
filesystem handles, internal exceptions, or other implementation
details.

## Context Contracts

### WorkspaceContext

`WorkspaceContext` identifies the resolved WCE workspace root.

It is an immutable value passed between application operations when
workspace scope needs to be explicit.

### ProjectContext

`ProjectContext` identifies:

- The workspace.
- The project ID.
- The resolved project directory.

A project context is a snapshot of identity and location. It does not
guarantee that the project still exists, remains registered, or is
available. Operations must verify current state through the appropriate
application services and stores.

### Security boundary

Contexts are not authorization credentials.

A caller must not gain access to a project merely by constructing a
`ProjectContext`. Authentication, authorization, and access policy
remain separate concerns for the future API and any other untrusted
interface.

The application layer is responsible for resolving contexts from
trusted WCE configuration and project registration data.

## Application Errors

Application services will progressively adopt the shared error
hierarchy in `worldengine.application.errors`.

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

### Exception chaining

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

## Compatibility Strategy

The existing application services currently return a mixture of:

- Domain models.
- Domain result objects.
- Dictionaries.
- Tuples.
- Native Python exceptions.

These existing interfaces remain unchanged during this foundation
stage.

The contract migration will proceed incrementally:

1. Establish shared base models, contexts, and errors.
2. Stabilize workspace, blueprint, planning, and construction
   contracts.
3. Stabilize task and artifact contracts.
4. Stabilize project, asset, and transfer contracts.
5. Add consistent transaction, concurrency, and recovery behavior.
6. Verify the resulting contracts and update the service
   architecture documentation.

Where an existing method must remain compatible, a new typed
entrypoint or adapter should be preferred over an unnecessary
breaking change.

## Design Constraints

- Domain models remain authoritative for domain validation.
- Application contracts must not duplicate domain rules.
- Application errors must not depend on HTTP or GUI frameworks.
- Context values must not be treated as authorization.
- Serialization must not expose internal persistence details.
- Existing CLI behavior must remain stable.
- No API or GUI transport is introduced by this foundation.
- No application-wide transaction coordinator is introduced
  prematurely.

## Testing

Contract tests should verify:

- Rejection of unknown model fields.
- String normalization.
- Immutability expectations.
- JSON-compatible serialization.
- Context path normalization.
- Required project identity.
- Stable application error codes.
- Error metadata serialization.

Service-level tests will be added as each service adopts the
contracts.
