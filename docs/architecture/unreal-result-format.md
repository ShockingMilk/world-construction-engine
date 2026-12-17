# WCE Unreal Generation Result Format

## Identity

- Format ID: `wce.unreal.result`
- Initial version: `1.0.0`
- Encoding: UTF-8 JSON
- Identity: SHA-256 over canonical JSON, excluding `result_id` and `generated_at`
- Transport: local filesystem

## Required provenance

A result identifies the WCE project, blueprint revision, source exchange export,
Unreal Engine version, WCEBridge version, spatial layout, generated level package,
and generated actor references. Each region actor records the exact WCE region ID
and name. Region IDs must match the source blueprint exactly, with no duplicates.

## Validation

WCE rejects unsupported versions, unknown fields, invalid result identities,
invalid Unreal object paths, duplicate region actors, and mismatches in project,
blueprint, fingerprint, export ID, spatial layout, or region identity. Before
registration, WCE rebuilds the exchange from the current source blueprint and
requires the rebuilt export ID to match the imported result's source export ID.

Unreal object paths are references into an Unreal project, not physical files.
WCE stores the result manifest as a generated project asset; it does not pretend
the referenced Unreal actors are local WCE files.
