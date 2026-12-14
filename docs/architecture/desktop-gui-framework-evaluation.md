# Desktop GUI Framework Evaluation

## 1. Decision

**Selected framework: PySide6 with Qt Widgets.**

PySide6 provides Python bindings for Qt and allows the desktop
application to use the existing WCE application services directly.

The initial implementation will use Qt Widgets rather than Qt Quick.

## 2. Requirements

The selected framework must support:

- macOS and Windows desktop environments.
- Direct integration with the Python application layer.
- Offline operation.
- Data-oriented interfaces and structured views.
- Keyboard navigation and accessibility.
- Long-term maintainability.
- Optional installation.
- Independent packaging for supported platforms.

## 3. Framework comparison

| Framework | Advantages | Trade-offs |
| --- | --- | --- |
| PySide6 | Mature desktop framework, Python integration, rich widgets, model/view architecture | Qt runtime size and licensing obligations |
| wxPython | Native-feeling controls, Python integration, cross-platform | Smaller ecosystem for some advanced interface patterns |
| Flet | Python-oriented development, modern presentation | Additional Flutter-oriented runtime and packaging considerations |
| Tauri with Python sidecar | Modern frontend and native shell | Introduces Rust, JavaScript, IPC, and a separate Python process |

## 4. Why PySide6

WCE is a data-oriented desktop application.

Its interface will need to display and manage:

- Projects.
- Blueprints.
- Asset catalogs.
- Construction plans.
- Tasks.
- Artifacts.
- Validation results.
- Project metadata.

Qt Widgets provides established controls for these responsibilities,
including tables, trees, dialogs, menus, and model/view interfaces.

PySide6 also allows the GUI to instantiate the existing
ApplicationContext directly.

No local HTTP server, separate frontend process, or IPC protocol is
needed for the initial desktop application.

## 5. Qt Widgets versus Qt Quick

Qt Widgets is selected for the first implementation.

Reasons:

- Strong fit for structured desktop workflows.
- Mature table and tree controls.
- Established dialog and menu patterns.
- Familiar keyboard interaction.
- Direct Python implementation.

Qt Quick may be evaluated later if WCE develops highly animated,
touch-oriented, or presentation-heavy workflows.

## 6. Licensing and distribution

PySide6 and Qt licensing must be reviewed before distributing
packaged WCE applications.

The use of an optional dependency does not eliminate the
distribution obligations of the selected Qt components.

The distribution process must account for:

- Applicable Qt license terms.
- Third-party notices.
- Dynamic linking and relinking requirements where applicable.
- Included Qt modules and their individual licenses.
- Packaging and redistribution requirements.

Official documentation:

- <https://doc.qt.io/qtforpython-6/>
- <https://doc.qt.io/qtforpython-6/licenses.html>
- <https://doc.qt.io/qtforpython-6/deployment/index.html>

The WCE project license and third-party dependency licenses must
be reviewed independently.

## 7. Packaging

The initial implementation will use an optional PySide6 dependency.

The packaging approach will be evaluated with `pyside6-deploy`.

Build and test packages separately on macOS and Windows.

Cross-compilation should not be assumed.

## 8. Final decision

PySide6 with Qt Widgets is the approved initial desktop framework.

The selection can be revisited if licensing, accessibility,
deployment, or performance testing identifies a material blocker.
