# Construction Plan Execution

## Purpose

The construction orchestration layer converts a validated, deterministic
ConstructionPlan into persistent ConstructionTask records.

It connects planning to execution without coupling the core engine to a
particular AI provider, procedural generator, 3D application, or runtime.

## Architecture

The execution pipeline is:

1. A blueprint defines the authoritative world specification.
2. The planning system creates a deterministic ConstructionPlan.
3. ConstructionManager imports the plan into the persistent TaskStore.
4. TaskStore maintains task status, dependencies, and checkpoints.
5. Construction adapters will eventually execute eligible tasks.
6. ArtifactStore will track generated outputs, validation, provenance,
   and approval.

The plan remains the source of intended construction work. The task store
is the source of execution state.

## Plan-to-task mapping

Every plan step becomes one persistent task.

Task payloads retain:

- Plan ID
- Blueprint ID
- Blueprint fingerprint
- Plan schema version
- Step ID
- Construction domain
- Target ID
- Expected artifact type
- Input fingerprint

This metadata allows execution records to be traced to their originating
blueprint and construction requirements.

## Dependencies

Plan dependencies are copied into TaskStore dependency relationships.

Tasks are imported in dependency-safe order. TaskStore remains responsible
for enforcing execution prerequisites.

A task cannot transition to running until all its dependencies are completed.

The orchestration layer does not independently schedule or execute work.

## Idempotency and recovery

Importing the same plan repeatedly reuses existing task mappings.

The importer also searches existing task payloads when a mapping is missing.
This supports recovery when a task was persisted but the corresponding
plan-to-task association was not.

The plan record and task mappings are stored in the same SQLite database
used by TaskStore.

A plan ID associated with different blueprint identity or fingerprint data
is rejected rather than silently reused.

## Persistence

Construction plan metadata and step-to-task associations are stored in:

- `construction_plans`
- `construction_plan_tasks`

Task details, dependencies, statuses, and checkpoints remain in the
existing TaskStore tables.

Artifact metadata remains in ArtifactStore tables.

These stores can share the same SQLite database file without duplicating
ownership of their respective records.

## Current limitations

This stage creates and tracks work. It does not execute construction tools.

The current importer supports successful repeated imports and recovery
from a task-to-mapping interruption. It is not yet a distributed scheduler
and does not provide concurrent multi-process import coordination.

The importer does not yet automatically reconcile changed plans with
previously imported plans. Change-impact analysis exists separately;
stale-task and artifact reconciliation will be integrated in a later stage.

Artifact registration and validation are not yet automatically triggered
by task completion.

## Next integration stages

1. Add CLI commands for importing and inspecting plans.
2. Reconcile blueprint changes with existing plans, tasks, and artifacts.
3. Add execution adapters and a controlled task runner.
4. Connect task completion to artifact registration and validation.
5. Add retry policies, failure recovery, and execution checkpoints.
6. Introduce parallel execution only after dependency and resource controls
   are established.
