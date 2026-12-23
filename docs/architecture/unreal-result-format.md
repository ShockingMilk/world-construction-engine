# WCE Unreal Generation Result Format

## Overview

The Unreal result format describes generated Unreal content and its
relationship to the originating World Construction Engine project.

Format ID:

`wce.unreal.result`

Encoding:

UTF-8 JSON.

Transport:

Local filesystem.

Identity:

SHA-256 over canonical JSON.

WCE supports multiple explicitly versioned result formats.

- Version `1.0.0`: generated region actor references.
- Version `2.0.0`: generation baseline and general scene snapshots.

Existing 1.0.0 results remain valid and are not migrated automatically.

---

# Version 1.0.0

## Identity

- Format version: `1.0.0`
- Identity: SHA-256 over canonical JSON
- Excluded from identity: `result_id`, `generated_at`

## Required content

A 1.0.0 result identifies:

- WCE project.
- Source blueprint and fingerprint.
- Source exchange export.
- Unreal Engine version.
- WCEBridge version.
- Spatial layout.
- Unreal level package.
- Generated region actors.

Each generated actor records:

- WCE region ID.
- Region name.
- Unreal actor label.
- Unreal object path.

## Validation

WCE rejects:

- Unsupported format versions.
- Unknown fields.
- Invalid result identities.
- Invalid Unreal object paths.
- Duplicate region IDs.
- Duplicate object paths.
- Actors outside the reported level package.
- Project, blueprint, fingerprint or export mismatches.
- Region sets that do not exactly match the source blueprint.

The original result format remains supported for historical records.

---

# Version 2.0.0

## Overview

Version 2.0.0 separates three concepts:

1. Generation operation.
2. Original generation baseline.
3. Captured Unreal scene snapshot.

This allows one generation operation to have multiple snapshots without
replacing or rewriting the original baseline.

## Top-level structure

A 2.0.0 result contains:

- `format_id`
- `format_version`
- `result_id`
- `provenance`
- `generation`
- `generation_baseline`
- `scene_snapshot`

## Identity model

Four identities are used.

### Generation ID

`generation_id` is a UUID identifying one generation operation.

It is persisted with generated Unreal objects.

Multiple snapshots may share the same generation ID.

### Baseline ID

`baseline_id` is a SHA-256 identity calculated from the original
generation baseline.

It excludes the baseline ID itself.

The baseline is immutable after generation.

### Snapshot ID

`snapshot_id` is a SHA-256 identity calculated from the scene snapshot.

It excludes:

- `snapshot_id`
- `captured_at`

Repeated captures of identical scene content therefore have the same
snapshot identity.

### Result ID

`result_id` is a SHA-256 identity calculated from the complete result.

It excludes:

- `result_id`
- `generation.generated_at`
- `scene_snapshot.captured_at`

Generation identity, baseline identity, snapshot identity, provenance,
and all other content remain part of the result identity.

## Canonical JSON

All identities use:

- UTF-8 encoding.
- Sorted object keys.
- Compact separators.
- Preserved Unicode.
- Rejection of non-finite JSON numbers.

The canonical representation is serialized with:

`sort_keys=True`

`separators=(",", ":")`

`ensure_ascii=False`

`allow_nan=False`

SHA-256 is calculated over the resulting UTF-8 bytes.

## Provenance

The provenance object identifies:

- WCE project ID and name.
- Blueprint ID and fingerprint.
- Source exchange export ID.
- Source exchange format ID and version.
- Unreal Engine version.
- WCEBridge version.

WCE validates these values against the original exchange document.

## Generation metadata

Generation metadata contains:

- Persistent generation UUID.
- Generation timestamp.
- Generation method.
- Initial Unreal level package.

Generation identity is independent of later scene captures.

## Generation baseline

The baseline records the original intended state of generated objects.

Each baseline object contains:

- Stable WCE object ID.
- Object type.
- Source blueprint ID.
- Source object ID.
- Intended transform.
- Intended dimensions, when available.
- Generation properties.

The baseline must be captured at generation time.

It must not be reconstructed from a later edited scene.

## Scene snapshot

The snapshot describes the tracked Unreal scene at capture time.

It contains:

- Snapshot identity.
- Capture timestamp.
- Current level package.
- Coordinate system.
- Tracked scene objects.

Each scene object contains:

- Stable object ID.
- Object type.
- Persistent identity.
- Actor label.
- Unreal object path.
- World transform.
- Bounds when available.
- Component information.
- Attachment relationships.
- Additional supported properties.

## Coordinate system

Version 2.0.0 explicitly identifies:

- Handedness: left.
- Up axis: Z.
- Length unit: centimeters.
- Rotation unit: degrees.
- Coordinate space: world.

Transforms contain:

- Location.
- Rotation.
- Scale.

All numeric values must be finite.

Component transforms are relative to their owning actor.

## Object identity

Scene object identity distinguishes:

- Logical WCE object ID.
- Persistent WCEBridge UUID.
- Current Unreal object path.

Actor labels and object paths are descriptive locators, not permanent
logical identities.

Supported origins:

- `wce_generated`
- `unreal_created`

WCE-generated objects require source blueprint and source object identity.

Unreal-created objects must not claim WCE source identity.

## Components

Components may contain:

- Persistent component UUID.
- Component name and class.
- Relative transform.
- Mesh reference.
- Material assignments.
- Bounds.
- Additional supported properties.

Asset references contain Unreal object paths and asset classes.

Content hashes are optional until a reliable asset hashing mechanism
is implemented.

## Attachments

Attachments identify parent scene objects and optional socket names.

Attachment references must resolve to objects in the same snapshot.

An object cannot attach to itself.

## Change detection

Change detection is performed by WCE, not trusted from the Unreal result.

WCE compares the immutable generation baseline with a scene snapshot.

Possible states include:

- Unchanged.
- Modified.
- Missing.
- Added.
- Unresolved.

Comparison tolerances are WCE policy and are not part of the result
identity calculation.

## Reconciliation

Reconciliation proposals are WCE-managed records separate from the
immutable Unreal result document.

Possible proposal states:

- Proposed.
- Accepted.
- Rejected.

Accepted proposals must be validated against the current WCE blueprint
revision before authoritative project data is changed.

## Validation

WCE rejects:

- Unsupported result versions.
- Unknown fields.
- Invalid deterministic identities.
- Invalid UUIDs.
- Duplicate object IDs.
- Duplicate Bridge IDs.
- Duplicate object paths.
- Invalid coordinate values.
- Non-finite transform values.
- Invalid transforms.
- Actors outside the reported level package.
- Invalid component identities.
- Invalid asset references.
- Invalid attachment references.
- Baseline and snapshot coordinate-system mismatches.
- Provenance mismatches.
- Baseline source-object mismatches.

Missing generated objects are valid snapshot conditions. They must remain
representable so WCE can report them during change analysis.

Manually created objects may be included when explicitly enrolled for
WCEBridge tracking.

## Version compatibility

Version 1.0.0 and 2.0.0 are independently validated.

WCE does not reinterpret a 1.0.0 result as a 2.0.0 snapshot.

Historical 1.0.0 result registrations remain valid.

New 2.0.0 results are registered using their own deterministic result
identities.
