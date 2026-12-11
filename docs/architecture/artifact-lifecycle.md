# Artifact Lifecycle and Plan Reconciliation

## Purpose

The World Construction Engine (WCE) maintains artifacts independently from construction tasks and construction-plan versions.

An artifact represents a generated or otherwise registered construction output. Its record retains its original provenance, source fingerprint, artifact type, validation history, and lifecycle status.

Construction plans may reuse an artifact from an earlier plan version when the relevant construction inputs remain compatible.

This document describes how artifact ownership, plan associations, and reconciliation work together.

## Sources of Truth

WCE separates responsibility across three persistent components.

| Component | Responsibility |
| --- | --- |
| `ArtifactStore` | Artifact records, original ownership, lifecycle status, validation history, and provenance |
| `ConstructionManager` | Associations between plan versions and artifacts, plus reconciliation history |
| `TaskStore` | Construction task status, dependencies, checkpoints, and task provenance |

The stores share a SQLite database in the current local implementation, but each component remains responsible for its own domain.

## Artifact Ownership and Plan Associations

Artifact ownership and plan association are different concepts.

The artifact record contains:

- Original `plan_id`.
- Original `step_id`.
- Artifact type.
- Relative artifact path.
- Source fingerprint.
- Content hash, when available.
- Media type.
- Lifecycle status.
- Provenance and metadata.
- Creation and update timestamps.

The `construction_plan_artifacts` table records which plan versions use or retain an association with an artifact.

An artifact originally created under Plan A may therefore be associated with Plan B and Plan C without changing its original ownership.

Conceptually:

    ArtifactStore
        Artifact A
          original_plan = Plan A
          original_step = world:example-world:foundation

    ConstructionManager
        Plan A -> Artifact A
        Plan B -> Artifact A
        Plan C -> Artifact A

The artifact's original provenance is never rewritten simply because a later plan reuses it.

## Association Validation

Before creating a plan-artifact association, ConstructionManager verifies:

1. The target plan exists.
2. The requested step exists in the persisted plan.
3. The artifact exists.
4. The artifact's original step matches the requested step.
5. The artifact type matches the plan step's artifact type.
6. The artifact source fingerprint matches the plan step's input fingerprint.
7. The artifact is in a reusable lifecycle state.

The reusable states are:

- `registered`
- `validated`
- `approved`

Artifacts in `rejected` or `stale` states cannot be newly associated as reusable construction outputs.

Associations are idempotent. Repeating an existing association does not create a duplicate record.

The database primary key also prevents duplicate associations for the same plan, step, and artifact.

## Reconciliation Behavior

When reconciling Plan A into Plan B, WCE evaluates artifacts associated with Plan A.

Artifact discovery includes two sources:

1. Artifacts originally registered against Plan A.
2. Artifacts associated with Plan A through an earlier reconciliation.

This second source is necessary for multi-generation reconciliation.

For each discovered artifact, WCE checks whether:

- The corresponding step exists in the new plan.
- The step's task was reused.
- The artifact step identity still matches.
- The artifact type still matches.
- The artifact source fingerprint still matches.
- The artifact status is reusable.

If all conditions hold, WCE associates the artifact with the new plan.

Otherwise, WCE marks the artifact stale unless it is already stale.

Artifacts are never deleted by reconciliation.

## Multi-Generation Reconciliation

Consider three plan versions:

    Plan A
      |
      | Reconcile
      v
    Plan B
      |
      | Reconcile
      v
    Plan C

Suppose an artifact is created under Plan A and reused by Plan B.

Its original artifact record still identifies Plan A as its owner. Plan B records its own association to the artifact.

When Plan B is reconciled into Plan C, ConstructionManager discovers the artifact through Plan B's association table. It does not depend solely on the artifact's original `plan_id`.

If the construction inputs remain compatible, Plan C receives its own association to the same artifact.

This supports linear reconciliation across multiple blueprint revisions without rewriting artifact provenance.

## Artifact Lifecycle

ArtifactStore remains authoritative for artifact status.

The current lifecycle transitions are:

| Current status | Allowed next statuses |
| --- | --- |
| `registered` | `validated`, `rejected`, `stale` |
| `validated` | `approved`, `rejected`, `stale` |
| `approved` | `rejected`, `stale` |
| `rejected` | `registered`, `stale` |
| `stale` | `registered` |

Validation attempts remain in artifact validation history.

Reconciliation does not delete validation records or rewrite the original artifact metadata.

A stale artifact remains available for historical inspection. It is not considered a reusable output for the current construction inputs.

## Idempotency

Repeated reconciliation of the same old and new plan versions must not:

- Create duplicate tasks.
- Create duplicate artifact associations.
- Rewrite original artifact ownership.
- Duplicate artifact records.
- Reset task status or checkpoints.
- Delete historical plan or artifact records.

The reconciliation result reports the artifacts eligible for reuse during that reconciliation, including artifacts whose association already existed.

## Current Scope and Limitations

The current implementation supports a linear plan-reconciliation history.

It does not yet provide independent branch-aware artifact validity.

Artifact status is global to the artifact record. If a later plan marks an artifact stale, that status applies to the artifact regardless of which historical plan versions retain associations to it.

This is intentional for the current linear construction workflow. A future branching model may need plan-lineage-specific validity or artifact derivation records so independent construction branches can retain different validity states.

The current implementation also does not provide an atomic transaction across TaskStore, ArtifactStore, and ConstructionManager operations.

All components use the same local SQLite database, but their individual operations are not yet coordinated as one cross-store transaction.

Distributed concurrency, remote artifact storage, generator execution, AI generation, and Unreal Engine integration remain outside this phase.

## Verification Expectations

The reconciliation test suite should verify:

- Artifact reuse when step inputs remain unchanged.
- Stale transitions when inputs change.
- Stale transitions when steps are removed.
- Preservation of original artifact ownership.
- Association validation against plan step identity.
- Association validation against artifact type.
- Association validation against source fingerprint.
- A-to-B-to-C artifact discovery and reuse.
- Idempotent repeated associations.
- Preservation of task state and artifact validation history.
- SQLite integrity and foreign-key integrity.
