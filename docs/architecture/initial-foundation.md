# Initial Architecture

## Purpose

This document describes the initial World Construction Engine foundation.

The architecture is intended to support a reusable, modular construction
platform without prematurely committing to a particular rendering engine,
AI provider, generation model, or project-specific implementation.

## Core Principles

### 1. Blueprint Authority

The blueprint is the authoritative description of intended world content.

AI systems and external tools may propose modifications, but they must
not silently overwrite established specifications.

Changes to authoritative specifications must be identifiable,
reviewable, and traceable.

### 2. Structured Data

Generated content must eventually be represented as structured,
validated project data.

A visual output alone is not sufficient.

### 3. Modular Integrations

Generation tools and AI models must be replaceable.

The engine should communicate through defined interfaces rather than
depending directly on a particular model provider or rendering tool.

### 4. Resumable Construction

Construction tasks must support:

- Persistent task records.
- Dependency relationships.
- Explicit status transitions.
- Checkpoints.
- Recovery after interruption.

### 5. Portable Storage

The engine separates:

- Operational state.
- Reference assets.
- Models.
- Generated assets.
- Temporary working data.

Large files should not be stored in Git.

Storage paths must be configurable and platform-independent.

## Initial Components

### Configuration

Loads and validates application settings.

Configuration is separate from implementation and supports
machine-specific local overrides.

### Storage

Provides portable locations for operational state and large assets.

The internal workspace stores the initial SQLite task database.

An optional external storage root may hold models, references,
generated content, caches, and large checkpoints.

### Blueprint Validation

Validates structured world definitions.

The initial schema supports:

- World identity.
- Description.
- Units.
- Regions.
- Elevation bounds.
- Rules.
- Metadata.

The schema is expected to expand as real construction requirements
are established.

### Registries

Maintains records for:

- Tools.
- Models.
- Datasets.

Each record includes source, version, licensing, attribution,
platform compatibility, and evaluation status.

Registry inclusion does not imply approval.

### Hardware Detection

Provides basic operating system, architecture, CPU, memory,
and storage information.

GPU detection and workload benchmarking are future responsibilities.

### Construction Task Store

SQLite provides the initial persistent task ledger.

Tasks support dependencies, status transitions, and checkpoints.

The task store is not yet an autonomous scheduler.

## Initial Data Flow

1. Load configuration.
2. Resolve storage locations.
3. Load a blueprint.
4. Validate the blueprint.
5. Create construction tasks.
6. Record task dependencies.
7. Execute work through future generation adapters.
8. Save checkpoints and generated outputs.
9. Validate results before integration.
10. Record approved changes.

## Current Limitations

The initial foundation does not yet provide:

- Terrain generation.
- Planetary simulation.
- Climate simulation.
- Ecosystem simulation.
- Character generation.
- AI agent orchestration.
- Model execution.
- GPU detection.
- Unreal Engine integration.
- Visual asset inspection.
- Automatic dependency invalidation.
- Distributed task execution.

These capabilities will be introduced when their requirements
and integration boundaries are understood.

## Platform Strategy

The initial development environment is macOS.

The architecture must remain portable to Windows and Linux.

Heavy generation and Unreal Engine integration are expected to
use a separate Windows workstation once its hardware is evaluated.

The engine must not assume that the development machine and
generation machine are the same computer.
