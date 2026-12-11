# Project Transfer Architecture

## Purpose

Project transfer provides a portable archive format for WCE projects.

A transfer archive contains project identity, the authoritative project
manifest, project blueprints, documentation, the portable asset catalog,
and managed asset files.

The engine's operational database is never included.

## Archive format

The archive is a ZIP file containing:

- `wce-project.yaml`
- `wce-transfer.json`
- `blueprints/`
- `documentation/` (optional)
- `assets/`

The transfer index contains a format version, project ID, and serialized
asset records.

## Identity

Project IDs and asset IDs are preserved during export and import.

The destination engine maintains its own project registration and asset
catalog databases.

## Storage

Project-local and external managed assets are included in the archive.
The archive stores asset-relative paths, not machine-specific absolute
paths.

Project-local storage is the default import destination.

External-storage import requires an explicit storage configuration and
a separate staged installation transaction.

## Integrity

Every exported asset is checked against its catalog SHA-256 and size.

Every imported asset is checked again before the project is registered.

## Safety

Imports reject:

- Existing destination directories.
- Absolute paths and parent-directory traversal.
- Symbolic links.
- Duplicate archive entries.
- Unsupported transfer versions.
- Project identity mismatches.
- Missing or modified asset files.

## Transaction behavior

Imports are extracted into a temporary staging directory.

The project directory is installed only after archive validation and
asset verification.

Project registration and catalog import occur after filesystem
installation. If either fails, the installed project directory and
partial registration are removed.

## Excluded data

Project transfer does not include:

- WCE engine configuration.
- SQLite operational databases.
- Construction task state.
- Reconciliation history.
- Runtime logs and temporary files.

These belong to the engine installation, not the portable project.
