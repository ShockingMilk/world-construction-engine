# Project Transfer Architecture

## Purpose

Project transfer provides a portable archive format for WCE projects.

A transfer archive contains:

- Project identity and manifest.
- The configured blueprint directory.
- Optional project documentation.
- A versioned transfer index.
- Portable asset metadata.
- Managed asset files.

The engine's operational database and workspace state are never included.

## Archive format

Transfer format version 1 is a ZIP archive containing:

- `wce-project.yaml`
- `wce-transfer.json`
- The project's configured blueprint directory.
- `documentation/` when present.
- `assets/` containing managed asset files.

The transfer index contains:

- Transfer format version.
- Project ID.
- Serialized asset records.

Asset files are stored beneath the archive's `assets/` directory using
their catalog-relative paths. Machine-specific absolute paths are not
stored.

## Identity

Project IDs and asset IDs are preserved during export and import.

An import does not merge into or overwrite an existing project. The
destination engine checks project identity and asset identity before
extracting archive contents.

The destination engine maintains its own project registration and asset
catalog databases.

Project and asset identity preflight checks improve error reporting and
avoid unnecessary extraction. The final insert operations are still
protected by SQLite write transactions and database uniqueness
constraints. The database constraints remain authoritative if another
process attempts a conflicting registration or import concurrently.

## Storage modes

An archive can be imported using either supported storage mode.

### Project-local storage

This is the default import mode.

Managed assets are installed under the imported project's configured
asset directory. The imported manifest and asset catalog records use
`project` storage mode.

### External storage

External import requires an explicitly configured external storage root.

The configured root must exist and be a directory. The final project
asset directory must not already exist. External assets are staged beside
their final destination and verified before installation.

The imported manifest and asset catalog records use `external` storage
mode, regardless of the storage mode recorded by the source archive.

The project directory does not contain a second copy of externally
managed asset files.

## Integrity

Export verifies each managed asset against its catalog SHA-256 digest
and recorded size.

Import validates asset metadata, verifies extracted archive files,
installs the assets in the selected storage location, and verifies the
installed files again.

The archive asset file set must match the asset records in the transfer
index. Missing and unreferenced asset files are rejected.

## Archive validation

Import validates archive structure and metadata before extracting
project content.

Validation includes:

- Supported transfer format version.
- Project identity matching the manifest.
- Valid project manifest and asset records.
- Unique project and asset identities.
- Unique, case-insensitive archive paths.
- Unique, case-insensitive asset-relative paths.
- Rejection of absolute paths, drive paths, parent traversal, dot
  segments, and unsafe separators.
- Rejection of symbolic links and special files.
- Rejection of encrypted entries and unsupported compression methods.
- Rejection of file/directory path conflicts.
- Entry-count, per-entry size, total size, metadata size, and
  compression-ratio limits.
- Rejection of archive files outside the permitted project areas.
- Rejection of missing or unreferenced managed asset files.

## Registration and rollback

Project and asset identity checks happen before archive extraction.

The import then:

1. Extracts into a temporary staging directory.
2. Validates and verifies the staged content.
3. Prepares managed assets in the selected storage mode.
4. Reserves a new project destination and installs the staged project
   files.
5. Installs staged external assets when external storage is selected.
6. Registers the project using create-only registration.
7. Imports asset catalog records in a database transaction.

Project registration and asset catalog insertion each acquire a SQLite
write reservation before changing data. Asset identity checks and asset
record inserts happen within the same catalog write transaction.

Existing project registrations and asset records are never updated by
import.

If a later step fails, the import attempts to remove only resources
created by that import:

- The project registration is removed only if it still points to the
  imported destination.
- The newly installed project directory is removed.
- The newly installed external asset directory is removed.
- Newly created empty external parent directories are removed where
  possible.
- Asset catalog inserts are rolled back by the catalog transaction.

The project store and asset catalog use separate database connections.
Their operations are therefore not represented as one cross-service
SQLite transaction. The import coordinates them with preflight checks
and compensating rollback.

Filesystem installation is staged and guarded by exclusive destination
creation. It is not claimed to be a single atomic transaction across the
project directory, external storage, and SQLite.

## Export behavior

Export refuses to overwrite an existing archive destination.

The archive is written to a uniquely named temporary file in the
destination directory. After the ZIP is closed successfully, the service
publishes it with a create-only hard link.

This publication step is atomic on filesystems that support hard links:
only one competing export can create a given destination. A destination
created after the initial existence check is not overwritten.

The temporary file is removed after publication or failure.

If the destination filesystem does not support hard links, export fails
safely. It does not fall back to replacement or overwrite behavior.

Managed asset files are checked against catalog integrity information
before they are added.

Symbolic links encountered in exported project directories are rejected.

## Excluded data

Project transfer does not include:

- WCE engine configuration.
- SQLite operational databases.
- Construction task state.
- Reconciliation history.
- Runtime logs.
- Temporary files.
- Engine-local workspace state.

These belong to the engine installation, not the portable project.
