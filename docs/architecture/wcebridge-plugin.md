# WCEBridge Unreal Editor Plugin

WCEBridge targets Unreal Engine 5.9 and is an Editor-only, Python-based plugin.
It has no dependency on WCE's Python package and validates exchange files using
Python's standard library so it can run in Unreal's embedded Python 3.11.

## Install

1. Copy `Plugins/WCEBridge` into the Unreal project's `Plugins` directory.
2. Enable **Python Editor Script Plugin** and **Editor Scripting Utilities**.
3. Enable WCEBridge and restart the editor if prompted.
4. In the Unreal Python console, run:

```python
import wcebridge

wcebridge.import_exchange(
    r"/path/to/wce-exchange.json",
    r"/path/to/wce-result.json",
)
```

The plugin creates one basic cube actor per region in a deterministic grid,
ordered by region ID. Actors carry export, blueprint fingerprint, and region ID
tags. The grid is explicitly schematic, not authoritative geography. It does
not replace existing actors; importing the same export twice into one level is
rejected. If generation fails, the plugin attempts to destroy only actors it
created during that invocation.

The result manifest records actor object paths. Save the Unreal level after
successful generation to persist the scene and make those references durable.
The plugin does not save the level automatically.

Python Editor scripting is not available to packaged runtime gameplay. A future
runtime pipeline requires a separate C++ and/or Blueprint adapter.
