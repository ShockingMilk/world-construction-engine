# Desktop GUI Workflows

## 1. Purpose

This document describes the implemented WCE desktop workflows.

The GUI remains a presentation layer. It does not independently
implement project registration, manifest validation, blueprint
validation, construction planning, asset persistence, or project
transfer rules.

## 2. Shared Project Selection

The main window owns one ProjectSelection object.

Worlds, Blueprints, Asset Library, Construction, and Project
Transfer receive the same selection instance.

Selecting a project on the Worlds page updates shared presentation
state. Other pages respond to the selection change.

The selected project does not replace or modify the authoritative
project manifest.

## 3. Worlds Workflow

The Worlds page supports:

- Listing projects registered with the current WCE installation.
- Creating a project at an explicitly selected directory.
- Opening and registering an existing WCE project.
- Inspecting project metadata and validation results.
- Updating project name and description.
- Removing a local project registration.

Removing a registration does not delete project files.

Project creation and registration use the existing project
application services.

## 4. Blueprint Workflow

Blueprint discovery is scoped to the selected project.

The configured blueprint directory comes from the project manifest
and is resolved by the ProjectService.

The initial discovery implementation lists immediate child files
with `.yaml` and `.yml` extensions. It does not recursively scan
arbitrary directories.

The page supports:

- Discovering project blueprints.
- Refreshing the project blueprint listing.
- Validating a selected project blueprint.
- Validating a separately selected YAML blueprint.
- Displaying blueprint identity and summary information.
- Previewing a deterministic construction plan.

Validation uses BlueprintService.

Plan previews use PlanningService and include the selected project ID.

The preview operation does not persist construction tasks or
register artifacts.

## 5. Asset Library Workflow

The Asset Library is scoped to the selected project.

It supports:

- Listing project assets.
- Searching by query, category, and tag.
- Importing a file.
- Editing asset metadata.
- Inspecting asset metadata.
- Verifying asset integrity.
- Removing an asset record.
- Explicitly choosing whether a managed file is also removed
  where supported by the service contract.

Asset metadata and file operations use the existing asset
application service and contract adapter.

The GUI must not bypass the asset catalog or storage service.

## 6. Construction Workflow

The Construction page supports:

- Discovering project blueprints.
- Importing a selected construction plan.
- Inspecting a persistent plan.
- Listing plan tasks.
- Updating task status through the task application contract.
- Inspecting related artifacts.
- Reconciling an existing plan against a newer blueprint version.

Plan previews and persistent plan imports remain distinct
operations.

Reconciliation must preserve the construction manager's
persistence and identity invariants.

## 7. Project Transfer Workflow

The Project Transfer page supports:

- Exporting the active project to a portable archive.
- Importing a project archive into a selected destination.
- Selecting project-local or external managed asset storage.
- Selecting the imported project after successful import.

Transfer uses the existing ProjectTransferService.

Project identity and asset identity are preserved.

Import into a registry that already contains the same project
identity is rejected. This is expected collision protection,
not a transfer failure.

The transfer service validates archive membership and paths,
asset integrity, and destination collisions.

## 8. Settings Workflow

Settings is a read-only view of resolved runtime configuration.

It displays:

- Application identity and version.
- Log level.
- Configuration file and configuration base directory.
- Workspace and operational database locations.
- Logs and temporary directories.
- Asset data root and storage mode.
- External storage configuration and availability.
- Registry location.

Opening or refreshing Settings must not create directories,
initialize databases, or write configuration.

Configuration editing is intentionally excluded until a safe
configuration persistence boundary is defined.

## 9. Navigation and Accessibility

Primary pages are ordered by PAGE_DEFINITIONS.

Keyboard shortcuts:

- Ctrl+1: Overview
- Ctrl+2: Worlds
- Ctrl+3: Blueprints
- Ctrl+4: Asset Library
- Ctrl+5: Construction
- Ctrl+6: Settings
- Ctrl+7: Project Transfer

Important controls and data tables have accessible names and
descriptions. Focus indicators and keyboard interaction are
part of the shared desktop theme.

Automated accessibility metadata tests do not replace manual
screen-reader testing.

## 10. Persistence Initialization

Opening the desktop application must not initialize project,
task, artifact, or asset persistence databases.

Settings uses resolved configuration and path inspection only.

The Worlds page loads registered projects only when the user
requests a refresh or performs a project operation.

Blueprint discovery occurs only after a project is selected.

This preserves ApplicationContext lazy initialization.

## 11. Error Handling

Service and validation errors are presented to the user.

Invalid blueprint documents remain visible as validation failures
rather than being silently omitted from explicit validation.

Project registration removal requires confirmation.

The GUI does not delete project files when removing a registration.

Project transfer preserves identity and rejects duplicate project
registrations rather than overwriting them.

## 12. Current Limitations

The desktop application does not yet provide:

- Blueprint authoring and editing.
- A complete autonomous construction execution interface.
- A generic background worker framework.
- Configuration editing and persistence.
- Undo and operation history presentation.
- Native installers and automatic application updates.
- Signed and notarized release artifacts.
- Full manual assistive-technology certification.

These are separate future capabilities and must not be implied
by the current desktop workflows.
