# Third-Party Licensing

## Purpose

This document describes how World Construction Engine evaluates
the licensing of external tools, models, datasets, assets, and
runtime dependencies.

## Separate Licensing Considerations

A single technology may contain several independently licensed
components.

For example:

- Source code.
- Runtime libraries.
- Model weights.
- Training datasets.
- Example assets.
- Documentation.
- Plugins.
- Bundled third-party libraries.

A license covering one component does not automatically cover
the others.

## Evaluation Requirements

Before approving a resource, record:

1. The authoritative source repository or distribution location.
2. The exact version or release.
3. The license applicable to the source code.
4. The license applicable to model weights or datasets.
5. Commercial-use restrictions.
6. Redistribution restrictions.
7. Modification and derivative-work restrictions.
8. Attribution requirements.
9. Platform and hardware restrictions.
10. Additional usage terms.

## Model Licensing

Model licensing requires particular care.

Do not assume that:

- Model code and weights have the same license.
- Training data is available for redistribution.
- A model permits commercial use.
- A model permits derivative models.
- A hosted service permits local deployment.
- Public availability grants unrestricted rights.

## Dataset Licensing

Dataset evaluation must consider:

- Copyright.
- Privacy.
- Consent and usage restrictions.
- Redistribution rights.
- Commercial use.
- Derivative work.
- Attribution.
- Geographic or jurisdictional restrictions.

## PySide6 and Qt

The WCE desktop application uses PySide6 as an optional dependency.

Qt for Python Community Edition is distributed under LGPLv3/GPLv3
terms. Qt also provides commercial licensing.

Official references:

- <https://doc.qt.io/qtforpython-6/>
- <https://doc.qt.io/qtforpython-6/licenses.html>
- <https://doc.qt.io/qtforpython-6/commercial/index.html>
- <https://doc.qt.io/qt-6/licensing.html>

The exact license obligations depend on the selected Qt release,
modules, included third-party components, and distribution method.

Before distributing a packaged desktop application:

1. Record the exact PySide6 and Qt versions.
2. Identify the Qt modules and shared libraries included.
3. Review the license for each included component.
4. Include required copyright and license notices.
5. Review applicable source-code and relinking obligations.
6. Preserve applicable third-party notices.
7. Review the deployment output for bundled components.
8. Obtain a licensing review before public or commercial
   distribution where appropriate.

Do not assume that using PySide6 as a Python dependency
automatically resolves redistribution obligations.

Do not assume that a successful executable build establishes
license compliance.

The WCE core package remains independent of PySide6 so that
users who do not need the desktop interface can install and use
the CLI and application services without the Qt dependency.

## Approval

A registry resource should remain `unassessed` or `candidate`
until its intended use has been reviewed.

Approved resources should include the evaluated version and
a reference to applicable license information.

## Changes

A new release may change licensing or introduce new bundled
components.

Re-evaluate licensing when adopting materially different versions.

## Project Licensing

World Construction Engine uses:

- MIT for software and executable resources.
- CC BY 4.0 for original written documentation.

Third-party resources retain their own licenses.

## No Assumption of Permission

A publicly downloadable resource is not automatically
free for unrestricted use.

When license terms are unclear, the resource remains
unapproved until reviewed.
