# Desktop GUI Workflows

## 1. Purpose

Stage 4 introduces the first functional WCE desktop workflows.

The implementation connects project management and blueprint
discovery to the existing application services.

The GUI remains a presentation layer. It does not implement
project registration, manifest validation, blueprint validation,
or construction planning independently.

## 2. Shared Project Selection

The main window owns one ProjectSelection object.

Worlds and Blueprints receive the same selection instance.

Selecting a project on the Worlds page updates the shared state.
The Blueprints page responds to this change and discovers
blueprints within the selected project's configured directory.

The selected project is presentation state. It does not replace
or modify the authoritative project manifest.

## 3. Worlds Workflow

The Worlds page supports:

- Listing projects registered with the current WCE installation.
- Creating a project at an explicitly selected directory.
- Opening and registering an existing WCE project.
- Inspecting project metadata and validation results.
- Updating project name and description.
- Removing a local project registration.

Removing a registration does not delete project files.

Project creation uses the existing ProjectService through
ProjectContractAdapter.

Opening a project uses the existing manifest loader and project
registration service.

Project identity is retained when project metadata is updated.

The GUI must not silently overwrite non-empty directories during
project creation.

## 4. Blueprint Workflow

Blueprint discovery is scoped to the selected project.

The configured blueprint directory comes from the project manifest
and is resolved by the ProjectService.

The initial discovery implementation lists immediate child files
with `.yaml` and `.yml` extensions.

It does not recursively scan arbitrary directories.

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

## 5. Read-Only Preview Boundary

Construction plan generation is deterministic and read-only.

The preview displays:

- Project identity.
- Blueprint identity.
- Blueprint fingerprint.
- Plan identity.
- Ordered plan steps.
- Step domains and targets.
- Artifact types.
- Step dependencies.

Importing a plan into persistent construction state is a separate
operation and is not performed by the preview action.

## 6. Persistence Initialization

Opening the desktop application must not initialize project,
task, or asset persistence databases.

The Worlds page loads registered projects only when the user
requests a refresh or performs a project operation.

Blueprint discovery occurs only after a project is selected.

Blueprint validation and plan preview use the existing read-only
application services.

This preserves ApplicationContext lazy initialization.

## 7. Error Handling

Service and validation errors are presented to the user.

Invalid blueprint documents remain visible as validation failures
rather than being silently omitted from the user's explicit
validation operation.

Project registration removal requires confirmation.

The GUI does not delete project files when removing a registration.

## 8. Current Limitations

The following remain future work:

- Project archive import and export dialogs.
- Blueprint authoring and editing.
- Recursive blueprint discovery.
- Blueprint comparison and change-impact visualization.
- Persistent plan import from the GUI.
- Asset Library workflows.
- Construction task and artifact workflows.
- Background workers for long-running operations.
- Settings editing and persistence.
- Undo and operation history presentation.

Project archive transfer and asset management belong to Stage 5.

## 9. Verification

Stage 4 tests should verify:

- Shared project selection.
- Project creation and registration.
- Project listing and inspection.
- Project metadata updates.
- Registration removal without file deletion.
- Blueprint discovery scoped to the selected project.
- Blueprint validation success and failure.
- Deterministic project-scoped plan previews.
- No task persistence created by preview.
- Lazy initialization retained at application startup.
