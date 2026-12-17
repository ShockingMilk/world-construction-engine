# WCE Unreal Exchange Format

## Identity

- Format ID: `wce.unreal.exchange`
- Initial format version: `1.0.0`
- Encoding: UTF-8 JSON
- Hash: SHA-256 over canonical JSON
- Transport: local filesystem

## Required content

The document contains:

- Producer identity and version.
- WCE project identity.
- Blueprint identity and source path.
- Complete validated blueprint document.
- Blueprint fingerprint.
- Deterministic construction plan.
- Export identity and creation timestamp.
- Spatial contract.

## Deterministic export identity

The export ID is calculated from canonical JSON containing the exchange
identity payload, excluding the export ID itself and creation timestamp.

Object keys are sorted, separators are compact, Unicode is preserved, and
non-finite JSON numbers are rejected.

The same project, blueprint, plan, and spatial contract therefore produce
the same export ID even when exported at different times.

## Validation

Consumers must reject:

- Unknown format IDs.
- Unsupported format versions.
- Unknown fields.
- Invalid embedded blueprints.
- Blueprint fingerprint mismatches.
- Plan identity or step mismatches.
- Unsafe project-relative source paths.
- Export identity mismatches.

## Spatial contract

The initial contract explicitly states that source coordinates and
geographic geometry are unavailable.

Unreal units are centimeters. The initial region arrangement uses
`schematic-region-grid-v1`.

This layout is a visualization aid, not canonical world geography.
