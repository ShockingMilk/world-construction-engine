# WCEBridge Unreal Editor Plugin

WCEBridge targets Unreal Engine 5.9 and is an Editor-only, Python-based plugin.
It has no dependency on WCE's Python package and validates exchange files using
Python's standard library so it can run in Unreal's embedded Python 3.11.

## Install

1. Copy `Plugins/WCEBridge` into the Unreal project's `Plugins` directory.
2. Enable **Python Editor Script Plugin** and **Editor Scripting Utilities**.
3. Enable WCEBridge and restart the editor if prompted.
4. Open the Unreal Python console.

## Import a WCE exchange

```python
import wcebridge

wcebridge.import_exchange(
    r"/path/to/wce-exchange.json",
    r"/path/to/wce-result.json",
)
```

The plugin creates one basic cube actor per region in a deterministic grid,
ordered by region ID. Actors carry export, blueprint fingerprint, and region ID
tags. The grid is explicitly schematic, not authoritative geography.

Actor tags are read and written through Unreal's editor-property API
(`get_editor_property("tags")` and `set_editor_property("tags", ...)`) for
compatibility with Unreal Engine 5.9.

Existing actors are never replaced. Importing the same export twice into one
level is rejected. If generation fails, the plugin attempts to destroy only
actors it created during that invocation.

After generation, save the Unreal level to persist the actors.

## Capture actors already in a level

If the actors already exist in the current level but a result manifest has not
yet been created, capture them without importing again:

```python
import wcebridge

wcebridge.capture_result_from_existing_actors(
    r"/path/to/wce-exchange.json",
    r"/path/to/wce-result.json",
)
```

Capture is read-only with respect to Unreal actors and the level. It does not
spawn, delete, move, rename, or modify actors.

The operation verifies:

- The active level is not a temporary `/Temp/...` editor world.
- The exact WCE export ID.
- The exact source blueprint fingerprint.
- A unique actor for every expected region.
- No unexpected region IDs carrying the export tag.
- Unique Unreal actor object paths.
- Actor object paths belonging to the currently active level package.

Incomplete or inconsistent actor sets are rejected. Non-Actor objects returned
by Unreal's actor subsystem are ignored. Existing result files are never
overwritten.

The result manifest records actor object paths. Save the Unreal level before
capture so those references correspond to a persisted level. WCEBridge does
not automatically save the level.

## Spatial authority

The initial generated region layout is schematic. It does not represent
authoritative geography because the current WCE blueprint schema does not
define geographic coordinates or boundaries.

## Runtime limitation

Python Editor scripting is not available to packaged runtime gameplay. A
future runtime pipeline requires a separate C++ and/or Blueprint adapter.
