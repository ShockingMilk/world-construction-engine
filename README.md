# World Construction Engine

**Blueprint in. World built.**

World Construction Engine (WCE) is a modular platform for constructing,
validating, and refining interactive worlds from structured blueprints,
reference material, and specialized generation tools.

The long-term objective is to provide a reusable construction platform
that can support independent creative and simulation projects.

Initial proving grounds include:

- Yenutilasin Interactive
- Starfleet Command

WCE is an independent project. Neither proving ground is intended to
become a dependency of the engine.

## Current Development Status

**Version:** 0.1.0  
**Stage:** Foundation implementation  
**Primary development environment:** macOS  
**Future heavy-generation environment:** Windows

The initial implementation establishes:

- Python package and command-line interface.
- Configuration and storage management.
- Structured world blueprint validation.
- Third-party tool, model, and dataset registries.
- Basic hardware capability reporting.
- SQLite construction task and checkpoint tracking.

Rendering, AI generation, simulation, and Unreal Engine integration
are intentionally not included in this initial foundation.

## Design Principles

1. Blueprint specifications are authoritative.
2. Generated content must be validated before becoming project data.
3. AI systems may propose changes but must not silently override
   established specifications.
4. Components should be replaceable and provider-independent.
5. Construction should be resumable through task tracking and checkpoints.
6. Generated content and large model files should remain outside Git.
7. Storage locations must be configurable and portable.
8. Third-party licensing and attribution must be tracked.
9. Human review should remain available at important milestones.
10. Prefer existing tools where practical rather than rebuilding
    specialized technology unnecessarily.

## Requirements

- Python 3.12 or newer
- Git
- macOS, Windows, or Linux
- External storage is optional

Unreal Engine and GPU-specific generation tools are not required
for the foundation.

## Installation

Clone the repository and enter its directory.

Create a virtual environment:

```bash
python3.12 -m venv .venv
