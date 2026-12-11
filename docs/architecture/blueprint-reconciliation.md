# Blueprint Reconciliation

## Purpose

Blueprint reconciliation compares two versions of a world blueprint and
determines which construction tasks and artifacts remain valid.

The goal is to avoid rebuilding unaffected work while preserving the
history of previous construction plans.

## Core principles

1. A blueprint remains the authoritative world specification.
2. Construction plans are immutable descriptions of intended work.
3. Task records represent persistent execution history.
4. A task may be associated with multiple plan versions.
5. Artifact records retain their original provenance.
6. Reconciliation never deletes historical tasks or artifacts.
7. Reuse requires matching construction inputs and dependencies.

## Versioned plan relationships

Each imported plan has its own record in `construction_plans`.

Plan metadata includes:

- Plan ID
- Blueprint ID
- Blueprint name
- Blueprint fingerprint
- Schema version
- Import timestamp
- Serialized construction plan

The `construction_plan_task_links` table associates plan steps with
persistent task records.

Unlike the original mapping table, the new association table does not
require task IDs to be unique across plans.

This permits an unchanged task to be referenced by multiple plan versions.

The original `construction_plan_tasks` table is retained as a legacy
migration source. Existing associations are copied into the new table
when the ConstructionManager initializes.

## Reconciliation history

The `construction_reconciliations` table records relationships between
previous and subsequent plan versions.

Each record retains:

- Previous plan ID
- New plan ID
- Reconciliation timestamp
- Reconciliation summary

Reconciliation history can be retrieved from either participating plan.
Repeating a reconciliation updates the existing relationship summary
instead of creating duplicate records.

## Task reuse

A task can be reused when:

- The corresponding step exists in both plans.
- Input fingerprints match.
- Construction domains match.
- Target IDs match.
- Artifact types match.
- Titles and descriptions match.
- The task's existing dependency IDs match the dependencies resolved
  in the new plan.

Task status is not reset during reuse.

A completed task remains completed. Its original payload, provenance,
timestamps, dependencies, and checkpoints remain unchanged.

If a task cannot be reused, reconciliation creates a new task with
provenance associated with the new plan.

## Dependency safety

Reconciliation processes steps in dependency-safe order.

A task is not reused merely because its own input fingerprint matches.
Its resolved dependency task IDs must also match.

This prevents a task from being incorrectly reused when one of its
prerequisites has changed.

## Artifact reuse

ArtifactStore remains the authoritative owner of artifact records.

The `construction_plan_artifacts` table associates existing artifact
records with additional plan versions without rewriting their original
provenance.

An artifact can be reused when:

- Its step remains reusable.
- Its artifact type matches the new plan step.
- Its source fingerprint matches the new step input fingerprint.
- Its status is not already stale.

Artifacts that do not satisfy these conditions are marked stale.

Artifact files are not deleted or moved. Validation history is retained.

## Removed and changed work

When a region is removed:

- Its old plan steps remain in the previous plan.
- Its task records remain available as history.
- Its artifacts are marked stale.
- The new plan no longer contains those regional steps.
- Downstream integration work is regenerated when its inputs change.

When a region changes:

- The changed regional steps are regenerated.
- Their downstream integration work is regenerated.
- Unchanged regions can retain their existing task and artifact records.

## Repeated reconciliation

Reconciliation is safe to repeat.

An already imported new plan reuses its existing task mappings.
Previously linked artifacts are not duplicated.
Previously stale artifacts remain stale.

This supports recovery from interrupted operations without creating
duplicate tasks or deleting previous records.

## SQLite migration

The original task association table used a unique constraint on task ID.

That constraint prevented one task from being referenced by multiple
plan versions.

The new `construction_plan_task_links` table provides the versioned
relationship while preserving the original table as a migration source.

No task, checkpoint, artifact, or validation record is deleted by this
migration.

Plan metadata columns are added to existing plan records when missing.
Older plan records are populated with complete metadata when that plan
is imported again.

## Current limitations

- Reconciliation is local SQLite orchestration, not a distributed
  transaction across multiple processes.
- Task creation and plan mapping use separate store transactions.
- Reconciliation does not execute generators.
- Artifact file contents are not automatically inspected or regenerated.
- Artifact reuse does not imply that an artifact has been revalidated
  for a new external validation policy.
- A stale artifact remains historical evidence; it must not be consumed
  as current output without regeneration or an explicit review process.

## Future integration

1. Controlled execution adapters.
2. Automatic artifact registration after task completion.
3. Generator-specific validation contracts.
4. Retry and checkpoint recovery policies.
5. Resource-aware parallel scheduling.
6. Explicit approval gates for generated world changes.
