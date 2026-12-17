# Unreal Engine Integration

## Target

The initial integration target is Unreal Engine 5.9.

WCE remains an engine-independent application. Unreal-specific functionality
must not introduce Unreal Engine imports or runtime dependencies into the
WCE core Python package.

The initial integration uses a local, versioned JSON exchange document and
an Unreal Editor plugin named `WCEBridge`.

## Integration responsibilities

WCE owns:

- Project and blueprint identity.
- Blueprint validation and revision fingerprints.
- Construction planning and dependency information.
- Export identity and provenance.
- Registration and verification of returned assets.

Unreal owns:

- Editor-side scene construction.
- Unreal object and asset creation.
- Native Unreal asset paths and object references.
- Editor-side validation and generation logs.

The exchange document is the boundary between the two systems.

## Initial workflow

1. Select a WCE project.
2. Select a validated blueprint inside that project.
3. Generate the deterministic construction plan.
4. Export a versioned exchange document.
5. Open the exchange document in WCEBridge.
6. Validate its format, blueprint fingerprint, and plan.
7. Generate a schematic 3D blockout in the Unreal Editor.
8. Write a result manifest containing generated asset references,
   export identity, blueprint fingerprint, and Unreal project information.
9. Import that result manifest into WCE and register the generated assets.

The importer must not silently accept unsupported exchange versions or
mismatched fingerprints.

## Spatial authority

The current WCE blueprint model contains region identities, names, biomes,
descriptions, and elevation bounds. It does not yet contain geographic
coordinates, polygon boundaries, or terrain meshes.

Consequently, the initial Unreal representation is a schematic blockout.
The `schematic-region-grid-v1` layout is deterministic and useful for
testing the pipeline, but it is not authoritative geography.

Future blueprint schema work must introduce explicit spatial definitions
before Unreal generation can claim geographic fidelity.

## Unreal implementation boundary

The first importer is an Unreal Editor plugin using editor Python APIs.
It is not a packaged-game runtime integration.

The plugin should use Unreal's supported Editor Python facilities and
should not depend on experimental Unreal MCP functionality.

If packaged runtime generation is later required, it will need a separately
designed runtime implementation, likely using C++ and/or Blueprints.

## Provenance and revisions

Every exchange document includes:

- WCE project identity.
- Blueprint identity and schema version.
- Canonical blueprint SHA-256 fingerprint.
- Deterministic construction plan identity.
- Export identity.
- Exchange format version.
- Spatial-authority declaration.

Generated assets must retain the export ID and source blueprint fingerprint
in their metadata or associated result manifest.

A later blueprint revision must not silently overwrite or claim ownership
of assets produced from an earlier revision.
