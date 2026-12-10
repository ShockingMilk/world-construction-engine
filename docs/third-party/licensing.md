# Third-Party Licensing

## Purpose

This document describes how World Construction Engine evaluates
the licensing of external tools, models, datasets, and assets.

## Separate Licensing Considerations

A single technology may contain several independently licensed
components.

For example:

- Source code.
- Model weights.
- Training datasets.
- Example assets.
- Documentation.
- Plugins.
- Bundled libraries.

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
10. Any additional acceptable-use terms.

## Model Licensing

Model licensing requires particular care.

Do not assume that:

- Model code and weights have the same license.
- Training data is available for redistribution.
- A model permits commercial use.
- A model permits derivative models.
- A hosted service permits local deployment.
- A model's public availability grants unrestricted rights.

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

## Approval

The registry status should remain `unassessed` or `candidate`
until the intended use has been reviewed.

Approved resources should include the evaluated version and
a reference to the applicable license information.

## Changes

A new release may change licensing or introduce new bundled
components.

Re-evaluate licensing when adopting materially different versions.

## Project Licensing

World Construction Engine uses:

- MIT for software and executable resources.
- CC BY 4.0 for original written documentation.

Third-party resources retain their own licenses.
