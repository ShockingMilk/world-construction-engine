# WCEBridge Unreal Editor Plugin

WCEBridge connects World Construction Engine projects to Unreal Engine 5.9.

It consists of:

- An editor-only C++ module for dockable Slate UI and native file dialogs.
- A Python integration for exchange validation, actor generation, and result capture.
- A versioned JSON exchange contract shared with WCE.

WCEBridge does not require the WCE Python package inside Unreal.

## Requirements

- Unreal Engine 5.9.
- Python Editor Script Plugin enabled.
- Xcode and the Unreal-compatible C++ build toolchain on macOS.
- A WCE project with a validated blueprint and exported exchange document.

## Install

1. Close Unreal Editor.
2. Copy `Plugins/WCEBridge` into the Unreal project's `Plugins` directory.
3. Ensure the Python Editor Script Plugin is enabled.
4. Rebuild the editor project/plugin if Unreal requests it.
5. Restart Unreal Editor.

The editor module adds **Window > WCEBridge**.

## WCEBridge panel

The dockable panel provides:

- **Browse Exchange**: select a WCE exchange JSON file.
- **Save As**: choose a new result manifest destination.
- **Import Exchange & Generate Regions**: invoke the validated Python importer.
- **Capture Existing Region Actors**: capture the current actors without modifying them.

The panel uses Unreal's native file dialogs.

## Import

Import creates one basic cube actor per region in a deterministic grid,
ordered by region ID.

Actors receive:

- WCE export ID.
- Blueprint fingerprint.
- Region ID.
- A WCEBridge actor folder.

The initial layout is schematic and is not authoritative geography.

Existing actors are never replaced. Re-importing the same export into one
level is rejected. If actor creation or result writing fails, the plugin
attempts to destroy only actors created during that invocation.

Import rejects temporary `/Temp/...` editor worlds.

After generation, inspect the actors and save the Unreal level manually.
WCEBridge does not automatically save the level.

## Capture

Capture creates a result manifest from actors already present in the active
level.

It is read-only with respect to Unreal actors and the level. It does not
spawn, delete, move, rename, or modify actors.

Capture verifies:

- The active level is not a temporary editor world.
- The exact WCE export ID.
- The exact source blueprint fingerprint.
- A unique actor for every expected region.
- No unexpected region IDs carrying the export tag.
- Unique Unreal actor object paths.
- Actor object paths belonging to the active level package.

Incomplete or inconsistent actor sets are rejected.

Existing result files are never overwritten.

## Result registration

The WCE CLI validates the result manifest against its source exchange and
current blueprint revision.

Registration is idempotent:

- An already registered result is recognized by its canonical result ID.
- Existing records are integrity-checked before reuse.
- Conflicting metadata or damaged existing files cause registration to stop.
- Legacy duplicate records are preserved; the CLI does not delete or rewrite
  historical assets.

## Spatial authority

The initial generated region layout is schematic. It does not represent
authoritative geography because the current WCE blueprint schema does not
define geographic coordinates or boundaries.

## Runtime limitation

Python Editor scripting is not available to packaged runtime gameplay.
A future runtime pipeline requires a separate C++ and/or Blueprint adapter.
