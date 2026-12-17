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

## WCE export command

The first export workflow is available through the WCE CLI:

```bash
wce unreal export <project-path> <blueprint-path> --output <exchange.json>
```

The command:

1. Loads and validates the WCE project manifest.
2. Confirms that the selected blueprint is inside the project.
3. Validates the blueprint and builds its deterministic construction plan.
4. Creates a versioned exchange document with blueprint and export identities.
5. Writes the exchange document to the explicitly selected output path.

Existing output files are protected by default. Use `--overwrite` to
explicitly replace an existing exchange file.

The exporter does not initialize the application workspace, create tasks,
register assets, or modify the project manifest or blueprint. Its only
write is the requested exchange document.

The output path cannot replace the project manifest or source blueprint.

Example:

```bash
wce unreal export \
  ~/Worlds/Yenutilasin \
  ~/Worlds/Yenutilasin/blueprints/yenutilasin.yaml \
  --output ~/Worlds/Yenutilasin/exports/unreal-exchange.json
```

The resulting document is ready for the WCEBridge Unreal Editor importer.
Region placement remains schematic until authoritative spatial definitions
are added to the WCE blueprint schema.

## WCEBridge Editor plugin

The initial plugin source is in `Plugins/WCEBridge/`. Install it into the
Unreal project's `Plugins/` directory, enable **Python Editor Script Plugin**
and **Editor Scripting Utilities**, enable WCEBridge, and restart the editor
if prompted. See `docs/architecture/wcebridge-plugin.md` for the complete
installation and Python-console workflow.

The plugin validates the exchange before creating actors. Its initial output
is one basic cube per region, arranged by stable region ID in the
`schematic-region-grid-v1` layout. Generated actors carry export ID, blueprint
fingerprint, and region ID tags. Existing generated actors are not replaced;
re-importing the same export into the same level is rejected. The plugin
attempts compensating cleanup if an import fails partway through.

After generation, save the Unreal level and return the result manifest to WCE:

```bash
wce unreal import-result <project-path> <exchange.json> <result.json>
```

WCE validates the result against the exchange, rebuilds the exchange from the
current project blueprint, and rejects stale revisions before registering the
result manifest as a `generated` project asset. See
`docs/architecture/unreal-result-format.md` for the result contract.

The result manifest stores Unreal object paths as references. It does not
copy Unreal actors or level packages into WCE's asset storage. The level must
be saved in Unreal for those references to remain durable.
