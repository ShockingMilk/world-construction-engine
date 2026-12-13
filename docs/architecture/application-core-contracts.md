# Core Application Service Contracts

## Purpose

This document describes the typed application contracts introduced for
the core WCE services:

- WorkspaceService
- BlueprintService
- PlanningService
- ConstructionService

These contracts establish predictable response structures for future
GUI and API consumers without changing the existing service interfaces.

## Compatibility Strategy

The existing services remain authoritative and retain their current
method signatures and return types.

The new adapters live in:

`worldengine.application.contract_services`

Each adapter receives an existing service instance and exposes typed
response contracts.

For example:

```python
from worldengine.application import (
    WorkspaceContractAdapter,
    create_application_context,
)

context = create_application_context(settings)

workspace = WorkspaceContractAdapter(context.workspace_service)
result = workspace.initialize()

print(result.workspace_root)
```

Existing callers may continue using `context.workspace_service`
directly. No existing CLI workflow needs to migrate in this stage.

## Workspace Contracts

`WorkspaceContractAdapter.initialize()` returns
`WorkspaceInitializationContract`.

It exposes:

- `workspace_root`
- `state_root`
- `logs_root`
- `temporary_root`
- `data_root`
- `external_storage`

The adapter calls the existing workspace initializer. It does not
change storage initialization or external-storage validation behavior.

`WorkspaceContractAdapter.inspect()` returns
`HardwareInspectionContract`.

It preserves the existing hardware report fields, including optional
CPU, memory, workspace capacity, external storage capacity, and GPU
detection status.

## Blueprint Contracts

`BlueprintContractAdapter.load()` and `.validate()` return
`BlueprintDocumentContract`.

The contract contains:

- Resolved source path.
- Blueprint ID and name.
- Schema version.
- Region count.
- JSON-compatible blueprint document.

The domain `WorldBlueprint` model remains authoritative for validation.
The adapter does not duplicate or weaken its validation rules.

Invalid files continue to raise the same exceptions as the existing
`BlueprintService`.

## Planning Contracts

`PlanningContractAdapter.create_from_blueprint()` and
`.create_from_file()` return `ConstructionPlanContract`.

The contract contains the deterministic plan identity, blueprint
fingerprint, project association, and ordered plan steps.

`analyze_blueprints()` and `analyze_files()` return
`ChangeImpactContract`.

The report retains changed paths, affected steps, obsolete steps,
fingerprints, and the `requires_rebuild` result.

Planning algorithms remain in the domain planning module.

## Construction Contracts

`ConstructionContractAdapter.import_blueprint()` and `.import_plan()`
return `PlanImportContract`.

The response includes the plan identity, task creation and reuse
counts, total task count, and step-to-task mapping.

`list_plan_tasks()` returns `PlanTaskListContract`.
It intentionally contains summary task fields only.

`inspect_plan()` returns `PlanInspectionContract`.
It includes the persisted plan metadata, detailed task records,
artifact associations, and reconciliation history.

`reconcile_blueprints()` returns `BlueprintReconciliationContract`,
combining the change-impact report and persistent reconciliation result.

`reconcile_plans()` returns `PlanReconciliationContract`.

The `ConstructionManager` remains authoritative for plan persistence,
task associations, artifact associations, and reconciliation.

## Serialization

All new response models inherit from `ContractModel`.

They therefore follow the shared conventions:

- Unknown fields are rejected.
- Strings are stripped of surrounding whitespace.
- Model fields are frozen after construction.
- `to_dict()` returns JSON-compatible data.
- `to_json()` returns JSON.

Tuple-valued fields serialize as JSON arrays.

These models provide shallow immutability, consistent with the
shared contract foundation. Nested dictionaries and lists should be
treated as read-only by consumers.

## Error Behavior

The adapters do not translate or suppress exceptions in this stage.

Existing domain and service exceptions continue to propagate. The
application error hierarchy will be adopted incrementally as service
error boundaries are stabilized.

This avoids changing established error behavior while the response
contracts are introduced.

## Explicit Non-Goals

This stage does not introduce:

- HTTP request or response handling.
- Authentication or authorization.
- New persistence tables or schema migrations.
- A transaction coordinator.
- Background execution or scheduling.
- Changes to construction algorithms.
- Changes to the existing CLI output.
- Automatic conversion of all domain exceptions.

## Verification

Tests cover:

- Workspace initialization and hardware inspection mapping.
- Blueprint loading and validation mapping.
- Construction plan and change-impact mapping.
- Plan import results.
- Summary and detailed task responses.
- Plan inspection.
- Blueprint and plan reconciliation.
- JSON-compatible contract serialization.

The existing service methods remain available and unchanged.
