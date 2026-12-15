# Desktop GUI Architecture

## 1. Purpose

The WCE desktop application provides an interactive interface
for managing projects, blueprints, assets, construction plans,
and project transfers.

The GUI consumes the existing application service layer.
It must not implement separate versions of domain or application
business logic.

## 2. Architecture

```text
PySide6 Desktop Presentation
    Main Window
    Navigation
    Pages
    Dialogs
    Accessibility
           |
           v
GUI Integration Layer
    Bootstrap
    Configuration Resolution
    Application Startup
           |
           v
Shared Application Layer
    ApplicationContext
    Application Services
    Contract Adapters
           |
           v
Domain and Persistence
    Projects
    Blueprints
    Assets
    Construction
    Tasks
    Artifacts
```

## 3. Application Context

The desktop application creates one ApplicationContext during
startup.

The same context is passed to the application window and its
workflow pages.

Pages must not independently construct application contexts.

The ApplicationContext retains its lazy initialization behavior.

Opening the desktop application or viewing Settings must not
automatically initialize persistent databases or create storage
directories.

## 4. Configuration

The CLI retains its existing configuration behavior.

The GUI resolves configuration in this order:

1. Explicit `--config` argument.
2. `WCE_CONFIG` environment variable.
3. Existing GUI-specific default configuration.
4. Built-in defaults rooted in the stable GUI application directory.

The GUI must not depend on the process working directory.

Default application configuration directories:

- macOS: `~/Library/Application Support/WCE`
- Windows: `%APPDATA%/WCE`
- Linux: `$XDG_CONFIG_HOME/WCE`, or `~/.config/WCE`

The default configuration file is:

`config/config.yaml`

No default configuration file is created automatically.

## 5. Presentation Responsibilities

The GUI is responsible for:

- Navigation.
- Input collection.
- Displaying application results.
- Presenting validation messages.
- Confirming operations that modify authoritative data.
- Displaying meaningful operational errors.
- Displaying configuration and storage status.
- Providing accessible controls and keyboard navigation.

The GUI is not responsible for:

- Blueprint validation rules.
- Construction planning algorithms.
- Project registration persistence.
- Asset catalog persistence.
- Task lifecycle rules.
- Artifact lifecycle rules.
- Project transfer validation.

These remain within their existing authoritative services.

## 6. Page Responsibilities

### Overview

Provides an application landing page and resolved workspace
and configuration information.

### Worlds

Provides project creation, opening, inspection, registration,
and management.

### Blueprints

Provides project-scoped blueprint discovery, validation,
and construction plan previews.

### Asset Library

Provides project-scoped asset browsing, metadata, and integrity
verification.

### Construction

Provides construction plan import, task inspection and status
management, artifact inspection, and blueprint reconciliation.

### Settings

Provides read-only application and storage configuration visibility.

The page must not create directories, initialize persistence,
or modify configuration merely by being opened.

### Project Transfer

Provides project archive export and import through the existing
project transfer application service.

Project identity and asset identity must remain preserved.

AI Studio is not included in the initial desktop shell.

It will be introduced only when its underlying generation and
approval workflows are defined.

## 7. Navigation and Keyboard Interaction

Primary navigation is ordered by PAGE_DEFINITIONS.

The page dictionary, navigation controls, and stacked page order
must use the same order.

Keyboard shortcuts:

| Shortcut | Page |
| --- | --- |
| Ctrl+1 | Overview |
| Ctrl+2 | Worlds |
| Ctrl+3 | Blueprints |
| Ctrl+4 | Asset Library |
| Ctrl+5 | Construction |
| Ctrl+6 | Settings |
| Ctrl+7 | Project Transfer |

Shortcuts must navigate to the same page as the corresponding
navigation control.

## 8. Accessibility

The desktop interface should support:

- Keyboard navigation.
- Visible focus indicators.
- Meaningful accessible names.
- Accessible descriptions for important controls.
- Logical focus order.
- Scalable text and layouts.
- Screen-reader-compatible controls.
- Clear validation and error messages.
- Keyboard navigation within data tables.

Accessibility tests verify important interface metadata and
navigation behavior. Manual screen-reader and assistive-technology
testing remains necessary on supported operating systems.

## 9. Threading

Qt widgets must only be accessed from the GUI thread.

Operations that may become long-running must use an appropriate
worker mechanism when their actual runtime warrants it.

Workers should:

1. Receive immutable operation inputs.
2. Call the appropriate application service.
3. Return structured results or errors through signals.
4. Avoid directly modifying GUI widgets.

The application does not introduce a generic worker framework
before an actual workflow requires one.

## 10. Optional Dependency

PySide6 is an optional dependency.

The core package, CLI, domain, and application layers must not
import Qt.

A core installation must continue to work without PySide6 installed.

The `gui` optional extra provides the desktop dependency.

## 11. Packaging

The initial deployment tool is `pyside6-deploy`.

The canonical deployment intent is stored in `pyproject.toml`.

Native builds are required for macOS and Windows. Linux can use
the same deployment configuration.

Packaging does not imply that an application is signed,
notarized, or installer-ready.

See `docs/architecture/desktop-gui-deployment.md`.

## 12. Testing

The desktop interface should have:

- Pure configuration-resolution tests.
- Headless Qt smoke tests.
- Navigation and shortcut tests.
- Accessibility metadata tests.
- Shared-context tests.
- Settings and lazy-initialization tests.
- Cross-platform CI coverage.
- Native packaging and manual verification.

The core application and CLI test suites remain mandatory.

## 13. Security and Data Integrity

The GUI must preserve existing service boundaries.

Filesystem operations must use validated application-service
operations rather than arbitrary UI-generated storage paths.

Destructive operations must require explicit confirmation.

Project identity, asset identity, and construction history
must be preserved.

No workflow may silently overwrite authoritative project data.

## 14. Future Expansion

Future desktop work may introduce:

- Blueprint authoring and editing.
- Construction execution and progress reporting.
- Background operation feedback.
- Undo and operation history presentation.
- AI-assisted construction and approval workflows.
- Advanced asset previews.
- Native installers and update distribution.

The desktop presentation layer must remain replaceable without
requiring changes to the underlying domain and application services.
