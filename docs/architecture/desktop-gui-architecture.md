# Desktop GUI Architecture

## 1. Purpose

The WCE desktop application provides the primary interactive
interface for managing projects and working with world blueprints.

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
    Presentation Models
           |
           v
GUI Integration Layer
    Bootstrap
    Configuration Resolution
    Application Startup
    Background Workers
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

The desktop application creates one ApplicationContext during startup.

The same context is passed to the application window and its
workflow pages.

Pages must not independently construct application contexts.

This preserves shared service composition and storage boundaries.

The ApplicationContext retains its existing lazy initialization
behavior.

Opening the desktop application must not automatically initialize
persistent databases or perform construction operations.

## 4. Configuration

The CLI and desktop application have different startup requirements.

The CLI retains its existing configuration behavior.

The GUI resolves configuration in this order:

1. Explicit `--config` argument.
2. `WCE_CONFIG` environment variable.
3. Existing platform-specific GUI configuration.
4. Built-in defaults rooted in the stable GUI application directory.

The GUI must not depend on the process working directory.

The initial platform-specific configuration directory is:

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

Provides an application landing page and workspace information.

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

Provides plan, task, and artifact inspection.

### Settings

Provides application and storage configuration visibility.

AI Studio is not included in the initial desktop shell.

It will be introduced only when its underlying generation and
approval workflows are defined.

## 7. Threading

Qt widgets must only be accessed from the GUI thread.

Operations that may become long-running must use an appropriate
worker mechanism.

Workers should:

1. Receive immutable operation inputs.
2. Call the appropriate application service.
3. Return structured results or errors through signals.
4. Avoid directly modifying GUI widgets.

The initial shell does not introduce a generic worker framework
before an actual workflow requires one.

## 8. Accessibility

The desktop interface should support:

- Keyboard navigation.
- Visible focus indicators.
- Meaningful accessible names.
- Logical focus order.
- Scalable text and layouts.
- Screen-reader-compatible controls.
- Clear validation and error messages.

Accessibility must be tested on supported operating systems.

## 9. Optional Dependency

PySide6 is an optional dependency.

The CLI, domain, and application layers must not import Qt.

A core installation must continue to work without PySide6 installed.

## 10. Testing

The desktop interface should have:

- Pure configuration-resolution tests.
- Headless Qt smoke tests.
- Navigation tests.
- Shared-context tests.
- Tests verifying lazy initialization.
- Cross-platform manual verification.

The core application and CLI test suites remain mandatory.

## 11. Security and Data Integrity

The GUI must preserve existing service boundaries.

Filesystem operations must use validated application-service
operations rather than arbitrary UI-generated storage paths.

Destructive operations must require explicit confirmation.

Project identity, asset identity, and construction history
must be preserved.

No workflow may silently overwrite authoritative project data.

## 12. Future Expansion

Future desktop milestones will introduce:

- Project management.
- Blueprint workflows.
- Asset management.
- Construction and artifact inspection.
- Project transfer.
- Background operation feedback.
- Platform-specific packaging.

The desktop presentation layer must remain replaceable without
requiring changes to the underlying domain and application services.
