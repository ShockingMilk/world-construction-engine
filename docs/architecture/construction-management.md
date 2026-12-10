# Construction Management

## Purpose

This document describes the first construction-management layer of World
Construction Engine (WCE).

It builds on the initial foundation by introducing deterministic planning,
dependency analysis, artifact records, provenance, validation contracts,
and blueprint change-impact analysis.

The implementation remains independent of Unreal Engine, individual AI
providers, and specific generation frameworks.

## Construction Plans

A construction plan is derived from a validated `WorldBlueprint`.

The initial baseline pipeline contains four stages:

1. World foundation.
2. Regional terrain.
3. Regional environment.
4. World integration.

Each region receives its own terrain and environment steps.

Independent regions can eventually be constructed in parallel. The plan
records prerequisites so a future scheduler can determine which work is
ready to execute.

A plan includes:

- A stable plan identifier.
- The source blueprint identifier.
- The source blueprint fingerprint.
- A schema version.
- Individual construction steps.
- Step identifiers and domains.
- Target identifiers.
- Expected artifact types.
- Prerequisite step identifiers.
- Input fingerprints.

The initial planner is deterministic. Identical validated blueprints
produce identical plan identifiers, step identifiers, dependencies,
and fingerprints.

The plan is a specification of work. It does not execute generation.

## Dependency Graph

The dependency graph represents prerequisite relationships.

An edge from one step to another means the first step must be completed
before the second step can execute.

The graph implementation provides:

- Unknown dependency detection.
- Self-dependency detection.
- Duplicate dependency detection.
- Circular dependency detection.
- Deterministic topological ordering.
- Transitive dependent lookup.

The graph is validated when it is created.

A future scheduler can use the topological order to identify executable
work and can use independent branches for parallel execution.

## Fingerprints

WCE uses SHA-256 fingerprints of canonical JSON representations.

Fingerprints serve different purposes:

- Blueprint fingerprint: identifies the complete blueprint content.
- World foundation fingerprint: identifies world-level construction inputs.
- Regional fingerprint: identifies the inputs for a specific region.
- Integration fingerprint: identifies the combined world and regional inputs.

Canonical serialization sorts mapping keys and removes insignificant
JSON formatting differences.

Regional fingerprints are calculated independently so that a change
to one region does not automatically invalidate every other region.

Fingerprints are identifiers for input content. They are not proof that
a generated artifact is correct.

## Change-Impact Analysis

Change-impact analysis compares two validated blueprint versions.

The report identifies:

- Changed specification paths.
- Construction steps affected in the new plan.
- Construction steps that are obsolete from the previous plan.
- Old and new plan identifiers.
- Old and new blueprint fingerprints.

### Regional changes

A change to a region affects that region's construction steps and
their downstream dependents.

For example, changing the biome of the Northern Highlands affects:

- Northern Highlands terrain.
- Northern Highlands environment.
- World integration.

It does not automatically invalidate the Southern Plains.

### World-level changes

Changes to world-level specifications conservatively affect the world
foundation and its downstream construction steps.

This behavior favors correctness over aggressive reuse.

### Added and removed regions

Added regions create new construction work.

Removed regions cause their previous construction steps to be reported
as obsolete. World integration is also affected.

### World identity changes

Changing the world identifier replaces the construction plan. All
previous steps become obsolete and all new steps require construction.

### Limitations

Change-impact analysis currently operates on the blueprint structure
and the baseline construction pipeline.

It does not yet understand arbitrary semantic relationships between
future terrain, climate, ecosystem, settlement, character, or narrative
systems.

More detailed dependency declarations will be introduced as those
construction domains are implemented.

## Artifact Records

Artifacts represent outputs produced or imported by construction steps.

The artifact store records:

- Artifact identifier.
- Plan identifier.
- Construction step identifier.
- Artifact type.
- Relative storage path.
- Optional SHA-256 content digest.
- Optional media type.
- Source fingerprint.
- Provenance metadata.
- Additional metadata.
- Lifecycle status.
- Creation and update timestamps.

Artifact records are stored in SQLite.

The artifact store can use the same database file as the existing task
store. It creates separate tables and indexes and does not modify the
existing task tables.

The initial implementation records artifact metadata. It does not
generate files, copy files, or verify that a referenced file exists.

Artifact paths must be relative and cannot traverse parent directories.

## Provenance

Provenance describes how an artifact was produced.

The initial implementation accepts structured provenance dictionaries
so that different generation systems can provide the information
appropriate to their workflows.

Recommended provenance fields include:

- `generator_type`
- `generator_id`
- `generator_version`
- `model_id`
- `model_version`
- `source_blueprint_id`
- `parameters`
- `input_artifact_ids`
- `notes`

The source fingerprint is stored separately on the artifact record.

A manual or imported artifact can identify its origin without requiring
an AI model or generation tool.

Provenance is descriptive metadata. It does not itself establish
licensing approval or prove that a tool was used correctly.

## Validation Contracts

A validation contract defines requirements for an artifact type.

The initial validator supports:

- Required fields.
- Field types.
- Numeric minimum and maximum values.
- Allowed values.
- Non-empty string requirements.
- Nested dictionary paths using dot notation.

Supported field types are:

- `string`
- `integer`
- `number`
- `boolean`
- `object`
- `array`
- `null`

Boolean values are not accepted as integers or numbers.

Numeric validation rejects non-finite values.

The validator reports all detectable issues in one result and does not
modify the supplied payload.

Contracts are currently defined in Python. A later milestone may add
versioned YAML or JSON contract files after the contract model has
been exercised by real construction domains.

## Artifact Lifecycle

The initial artifact statuses are:

| Status | Meaning |
| --- | --- |
| `registered` | Artifact metadata has been recorded. |
| `validated` | The artifact passed a validation contract. |
| `approved` | The artifact has received explicit approval. |
| `rejected` | The artifact failed validation or was rejected. |
| `stale` | The artifact no longer represents current construction inputs. |

Validation does not automatically approve an artifact.

Approval is a separate explicit action.

An approved artifact can become stale when its source specifications
change.

A stale artifact must be reviewed or regenerated before it is treated
as current.

Every validation attempt is retained in validation history.

## Storage

The artifact store uses the existing internal operational database path:

`.wce/workspace/state/tasks.sqlite3`

The database path can be supplied directly when creating an
`ArtifactStore`.

Artifact file paths are relative metadata. Actual file placement and
external storage management remain responsibilities of the storage
layer and future artifact integration services.

## Current Limitations

This milestone does not yet provide:

- Actual terrain or environment generation.
- AI model execution.
- External tool execution.
- An autonomous construction scheduler.
- Automatic artifact file creation.
- Automatic artifact hashing from disk.
- Automatic artifact invalidation when a blueprint changes.
- Automatic approval.
- Distributed execution.
- Semantic dependency discovery across arbitrary world domains.

The current components provide the data structures and deterministic
logic needed to build those capabilities safely.

## Next Integration Direction

The next construction-management work should connect:

1. Construction plans to persistent task records.
2. Plan dependencies to task dependencies.
3. Task completion to artifact registration.
4. Artifact validation to explicit approval.
5. Blueprint revisions to stale-artifact identification.
6. Construction steps to interchangeable generation adapters.

Generation adapters should remain separate from the planner and
artifact store.
