"""Unreal Editor importer behavior tested with a small fake editor API."""

from __future__ import annotations

import json
import sys
import types
from pathlib import Path

import pytest

from worldengine.integrations.unreal.exchange import (
    create_exchange_document,
    write_exchange_document,
)

PLUGIN_PYTHON = Path(__file__).resolve().parents[1] / "Plugins" / "WCEBridge" / "Content" / "Python"

if str(PLUGIN_PYTHON) not in sys.path:
    sys.path.insert(0, str(PLUGIN_PYTHON))

from wcebridge.importer import (  # noqa: E402
    capture_result_from_existing_actors,
    import_exchange,
)


class FakeVector:
    def __init__(self, x: float, y: float, z: float) -> None:
        self.x, self.y, self.z = x, y, z


class FakeComponent:
    def __init__(self) -> None:
        self.mesh = None

    def set_static_mesh(self, mesh) -> None:
        self.mesh = mesh


class FakeWorld:
    def __init__(
        self,
        level_package: str = "/Game/Maps/Main",
    ) -> None:
        self.level_package = level_package

    class Package:
        def __init__(self, name: str) -> None:
            self.name = name

        def get_name(self) -> str:
            return self.name

    def get_outermost(self):
        return FakeWorld.Package(self.level_package)


class FakeEditorSubsystem:
    def __init__(self, world: FakeWorld) -> None:
        self.world = world

    def get_editor_world(self):
        return self.world


class FakeActor:
    def __init__(
        self,
        location,
        bounds_extent: tuple[float, float, float] = (50.0, 50.0, 50.0),
    ) -> None:
        self.location = location
        self.bounds_extent = bounds_extent
        self.component = FakeComponent()
        self._tags: list[str] = []
        self.label = "StaticMeshActor"
        self.folder = ""

    def get_editor_property(self, property_name: str):
        if property_name == "tags":
            return list(self._tags)

        raise AttributeError(f"Unknown editor property: {property_name}")

    def set_editor_property(
        self,
        property_name: str,
        value,
    ) -> None:
        if property_name == "tags":
            self._tags = list(value)
            return

        raise AttributeError(f"Unknown editor property: {property_name}")

    @property
    def tags(self) -> list[str]:
        """Convenience accessor for test assertions."""
        return list(self._tags)

    def get_component_by_class(self, component_class):
        return self.component

    def get_actor_bounds(
        self,
        only_colliding_components: bool,
        include_from_child_actors: bool,
    ):
        return (
            self.location,
            FakeVector(*self.bounds_extent),
        )

    def set_actor_label(
        self,
        label: str,
        mark_dirty: bool = True,
    ) -> None:
        self.label = label

    def get_actor_label(self) -> str:
        return self.label

    def set_folder_path(self, folder: str) -> None:
        self.folder = folder

    def get_path_name(self) -> str:
        return "/Game/Maps/Main.Main:PersistentLevel." + self.label.replace(" ", "_")


class FakeNonActor:
    """Represents objects such as WorldDataLayers in subsystem results."""

    def get_name(self) -> str:
        return "WorldDataLayers"


class FakeSubsystem:
    def __init__(
        self,
        fail_on_spawn: int | None = None,
    ) -> None:
        self.actors: list[object] = []
        self.spawn_count = 0
        self.fail_on_spawn = fail_on_spawn

    def get_all_level_actors(self):
        return list(self.actors)

    def spawn_actor_from_class(
        self,
        actor_class,
        location,
        rotation,
    ):
        self.spawn_count += 1

        if self.spawn_count == self.fail_on_spawn:
            return None

        actor = FakeActor(location)
        self.actors.append(actor)

        return actor

    def destroy_actor(self, actor) -> bool:
        self.actors.remove(actor)
        return True


def _fake_unreal(
    subsystem: FakeSubsystem,
    *,
    level_package: str = "/Game/Maps/Main",
):
    module = types.ModuleType("unreal")

    module.EditorActorSubsystem = type(
        "EditorActorSubsystem",
        (),
        {},
    )

    module.UnrealEditorSubsystem = type(
        "UnrealEditorSubsystem",
        (),
        {},
    )

    module.StaticMeshActor = type(
        "StaticMeshActor",
        (),
        {},
    )

    module.StaticMeshComponent = type(
        "StaticMeshComponent",
        (),
        {},
    )

    module.Vector = FakeVector
    module.Rotator = lambda: object()

    editor_subsystem = FakeEditorSubsystem(FakeWorld(level_package))

    def get_editor_subsystem(subsystem_class):
        if subsystem_class is module.EditorActorSubsystem:
            return subsystem

        if subsystem_class is module.UnrealEditorSubsystem:
            return editor_subsystem

        return None

    module.get_editor_subsystem = get_editor_subsystem

    module.EditorAssetLibrary = types.SimpleNamespace(load_asset=lambda path: object())

    module.SystemLibrary = types.SimpleNamespace(get_engine_version=lambda: "5.9.0-test")

    module.log = lambda message: None
    module.log_error = lambda message: None

    return module


def _add_exchange_actors(
    subsystem: FakeSubsystem,
    exchange_path: Path,
    *,
    fingerprint: str | None = None,
    duplicate_region: bool = False,
    wrong_level: bool = False,
) -> None:
    exchange = json.loads(exchange_path.read_text(encoding="utf-8"))

    for region in exchange["blueprint_document"]["regions"]:
        actor = FakeActor(FakeVector(0, 0, 0))

        actor.label = "WCE Region - " + region["name"]

        actor.set_editor_property(
            "tags",
            [
                "WCE_EXPORT_ID=" + exchange["export_id"],
                "WCE_BLUEPRINT_FINGERPRINT="
                + (fingerprint or exchange["blueprint"]["fingerprint"]),
                "WCE_REGION_ID=" + region["id"],
            ],
        )

        if wrong_level:
            actor.get_path_name = lambda: "/Game/Other.Other:PersistentLevel.Actor"

        subsystem.actors.append(actor)

    if duplicate_region:
        duplicate = FakeActor(FakeVector(0, 0, 0))

        duplicate.label = "Duplicate Region"

        duplicate.set_editor_property(
            "tags",
            subsystem.actors[0].tags,
        )

        subsystem.actors.append(duplicate)


def _exchange(tmp_path: Path) -> Path:
    root = tmp_path / "project"
    blueprints = root / "blueprints"

    blueprints.mkdir(parents=True)

    (root / "wce-project.yaml").write_text(
        """\
schema_version: "1.0"
project:
  id: "11111111-1111-4111-8111-111111111111"
  name: "Importer Test"
  description: ""
  created_at: "2026-01-01T00:00:00+00:00"
  updated_at: "2026-01-01T00:00:00+00:00"
blueprints:
  directory: blueprints
assets:
  storage_mode: project
  directory: assets

""",
        encoding="utf-8",
    )

    blueprint = blueprints / "world.yaml"

    blueprint.write_text(
        """\
schema_version: "1.0"
id: test-world
name: Test World
regions:
  - id: north
    name: Northern Reach
    biome: forest
  - id: south
    name: Southern Reach
    biome: grassland

""",
        encoding="utf-8",
    )

    document = create_exchange_document(
        root,
        blueprint,
    )

    path = tmp_path / "exchange.json"

    write_exchange_document(
        document,
        path,
    )

    return path


def test_capture_existing_actors_creates_manifest_without_mutation(
    tmp_path: Path,
    monkeypatch,
) -> None:
    exchange = _exchange(tmp_path)
    result_path = tmp_path / "captured-result.json"

    subsystem = FakeSubsystem()

    _add_exchange_actors(
        subsystem,
        exchange,
    )

    subsystem.actors.insert(
        0,
        FakeNonActor(),
    )

    original_actors = list(subsystem.actors)

    original_tags = [actor.tags for actor in subsystem.actors if isinstance(actor, FakeActor)]

    original_labels = [actor.label for actor in subsystem.actors if isinstance(actor, FakeActor)]

    monkeypatch.setitem(
        sys.modules,
        "unreal",
        _fake_unreal(subsystem),
    )

    returned = capture_result_from_existing_actors(
        str(exchange),
        str(result_path),
    )

    payload = json.loads(result_path.read_text(encoding="utf-8"))

    assert returned == str(result_path.resolve())

    assert len(payload["generated_actors"]) == 2

    assert {item["region_id"] for item in payload["generated_actors"]} == {
        "north",
        "south",
    }

    assert subsystem.actors == original_actors

    assert [
        actor.tags for actor in subsystem.actors if isinstance(actor, FakeActor)
    ] == original_tags

    assert [
        actor.label for actor in subsystem.actors if isinstance(actor, FakeActor)
    ] == original_labels


def test_capture_rejects_temporary_level(
    tmp_path: Path,
    monkeypatch,
) -> None:
    exchange = _exchange(tmp_path)
    result_path = tmp_path / "captured-result.json"

    subsystem = FakeSubsystem()

    _add_exchange_actors(
        subsystem,
        exchange,
    )

    monkeypatch.setitem(
        sys.modules,
        "unreal",
        _fake_unreal(
            subsystem,
            level_package="/Temp/Untitled_1",
        ),
    )

    with pytest.raises(
        RuntimeError,
        match="temporary",
    ):
        capture_result_from_existing_actors(
            str(exchange),
            str(result_path),
        )

    assert not result_path.exists()


def test_capture_rejects_missing_region_actor(
    tmp_path: Path,
    monkeypatch,
) -> None:
    exchange = _exchange(tmp_path)
    result_path = tmp_path / "captured-result.json"

    subsystem = FakeSubsystem()

    _add_exchange_actors(
        subsystem,
        exchange,
    )

    subsystem.actors.pop()

    monkeypatch.setitem(
        sys.modules,
        "unreal",
        _fake_unreal(subsystem),
    )

    with pytest.raises(
        ValueError,
        match="missing WCE actors",
    ):
        capture_result_from_existing_actors(
            str(exchange),
            str(result_path),
        )

    assert not result_path.exists()


def test_capture_rejects_duplicate_region_actor(
    tmp_path: Path,
    monkeypatch,
) -> None:
    exchange = _exchange(tmp_path)
    result_path = tmp_path / "captured-result.json"

    subsystem = FakeSubsystem()

    _add_exchange_actors(
        subsystem,
        exchange,
        duplicate_region=True,
    )

    monkeypatch.setitem(
        sys.modules,
        "unreal",
        _fake_unreal(subsystem),
    )

    with pytest.raises(
        ValueError,
        match="Multiple Unreal actors",
    ):
        capture_result_from_existing_actors(
            str(exchange),
            str(result_path),
        )

    assert not result_path.exists()


def test_capture_rejects_wrong_blueprint_fingerprint(
    tmp_path: Path,
    monkeypatch,
) -> None:
    exchange = _exchange(tmp_path)
    result_path = tmp_path / "captured-result.json"

    subsystem = FakeSubsystem()

    _add_exchange_actors(
        subsystem,
        exchange,
        fingerprint="0" * 64,
    )

    monkeypatch.setitem(
        sys.modules,
        "unreal",
        _fake_unreal(subsystem),
    )

    with pytest.raises(
        ValueError,
        match="mismatched blueprint fingerprint",
    ):
        capture_result_from_existing_actors(
            str(exchange),
            str(result_path),
        )

    assert not result_path.exists()


def test_capture_rejects_actor_from_another_level(
    tmp_path: Path,
    monkeypatch,
) -> None:
    exchange = _exchange(tmp_path)
    result_path = tmp_path / "captured-result.json"

    subsystem = FakeSubsystem()

    _add_exchange_actors(
        subsystem,
        exchange,
        wrong_level=True,
    )

    monkeypatch.setitem(
        sys.modules,
        "unreal",
        _fake_unreal(subsystem),
    )

    with pytest.raises(
        ValueError,
        match="currently active level package",
    ):
        capture_result_from_existing_actors(
            str(exchange),
            str(result_path),
        )

    assert not result_path.exists()


def test_capture_does_not_overwrite_existing_manifest(
    tmp_path: Path,
    monkeypatch,
) -> None:
    exchange = _exchange(tmp_path)
    result_path = tmp_path / "captured-result.json"

    result_path.write_text(
        "preserve me",
        encoding="utf-8",
    )

    subsystem = FakeSubsystem()

    _add_exchange_actors(
        subsystem,
        exchange,
    )

    monkeypatch.setitem(
        sys.modules,
        "unreal",
        _fake_unreal(subsystem),
    )

    with pytest.raises(FileExistsError):
        capture_result_from_existing_actors(
            str(exchange),
            str(result_path),
        )

    assert result_path.read_text(encoding="utf-8") == "preserve me"


def test_importer_generates_regions_and_result_manifest(
    tmp_path: Path,
    monkeypatch,
) -> None:
    exchange = _exchange(tmp_path)
    result_path = tmp_path / "result.json"

    subsystem = FakeSubsystem()

    subsystem.actors.append(FakeNonActor())

    monkeypatch.setitem(
        sys.modules,
        "unreal",
        _fake_unreal(subsystem),
    )

    returned = import_exchange(
        str(exchange),
        str(result_path),
    )

    assert returned == str(result_path.resolve())

    generated = [actor for actor in subsystem.actors if isinstance(actor, FakeActor)]

    assert len(generated) == 2

    payload = json.loads(result_path.read_text(encoding="utf-8"))

    assert {actor["region_id"] for actor in payload["generated_actors"]} == {
        "north",
        "south",
    }

    assert all(any(tag.startswith("WCE_EXPORT_ID=") for tag in actor.tags) for actor in generated)


def test_importer_rejects_duplicate_export_without_mutation(
    tmp_path: Path,
    monkeypatch,
) -> None:
    exchange = _exchange(tmp_path)

    subsystem = FakeSubsystem()

    monkeypatch.setitem(
        sys.modules,
        "unreal",
        _fake_unreal(subsystem),
    )

    import_exchange(
        str(exchange),
        str(tmp_path / "first-result.json"),
    )

    actor_count = len(subsystem.actors)

    with pytest.raises(
        ValueError,
        match="already been imported",
    ):
        import_exchange(
            str(exchange),
            str(tmp_path / "second-result.json"),
        )

    assert len(subsystem.actors) == actor_count


def test_importer_rejects_existing_geometry_collision(
    tmp_path: Path,
    monkeypatch,
) -> None:
    exchange = _exchange(tmp_path)
    result_path = tmp_path / "collision-result.json"

    subsystem = FakeSubsystem()

    # The second planned region, Southern Reach, is at (0, 1200, 0).
    obstacle = FakeActor(FakeVector(0.0, 1200.0, 0.0))

    obstacle.label = "Existing Obstacle"

    subsystem.actors.append(obstacle)

    original_location = obstacle.location
    original_tags = obstacle.tags
    original_label = obstacle.label

    monkeypatch.setitem(
        sys.modules,
        "unreal",
        _fake_unreal(subsystem),
    )

    with pytest.raises(
        ValueError,
        match="existing geometry conflicts",
    ) as error:
        import_exchange(
            str(exchange),
            str(result_path),
        )

    message = str(error.value)

    assert "Existing Obstacle" in message
    assert "Southern Reach" in message
    assert "(0.0, 1200.0, 0.0)" in message

    # The existing obstacle must remain untouched.
    assert subsystem.actors == [obstacle]
    assert obstacle.location is original_location
    assert obstacle.tags == original_tags
    assert obstacle.label == original_label

    # Preflight must prevent all spawning.
    assert subsystem.spawn_count == 0

    # No result manifest may be created.
    assert not result_path.exists()


def test_importer_allows_face_to_face_contact(
    tmp_path: Path,
    monkeypatch,
) -> None:
    exchange = _exchange(tmp_path)
    result_path = tmp_path / "contact-result.json"

    subsystem = FakeSubsystem()

    # Southern Reach is centered at (0, 1200, 0).
    # Its X-positive face is at X=50.
    # This obstacle's X-negative face is also at X=50.
    obstacle = FakeActor(FakeVector(100.0, 1200.0, 0.0))

    obstacle.label = "Adjacent Obstacle"

    subsystem.actors.append(obstacle)

    monkeypatch.setitem(
        sys.modules,
        "unreal",
        _fake_unreal(subsystem),
    )

    returned = import_exchange(
        str(exchange),
        str(result_path),
    )

    assert returned == str(result_path.resolve())

    generated = [
        actor
        for actor in subsystem.actors
        if isinstance(actor, FakeActor) and actor is not obstacle
    ]

    assert len(generated) == 2
    assert subsystem.spawn_count == 2
    assert result_path.exists()
    assert obstacle in subsystem.actors


@pytest.mark.parametrize(
    "spacing_cm",
    [
        0.0,
        -1.0,
        float("nan"),
        float("inf"),
        float("-inf"),
    ],
)
def test_importer_rejects_invalid_spacing(
    tmp_path: Path,
    monkeypatch,
    spacing_cm: float,
) -> None:
    exchange = _exchange(tmp_path)
    result_path = tmp_path / "invalid-spacing-result.json"

    subsystem = FakeSubsystem()

    monkeypatch.setitem(
        sys.modules,
        "unreal",
        _fake_unreal(subsystem),
    )

    with pytest.raises(
        ValueError,
        match="finite positive",
    ):
        import_exchange(
            str(exchange),
            str(result_path),
            spacing_cm=spacing_cm,
        )

    assert subsystem.spawn_count == 0
    assert subsystem.actors == []
    assert not result_path.exists()


def test_importer_rolls_back_actors_after_partial_failure(
    tmp_path: Path,
    monkeypatch,
) -> None:
    exchange = _exchange(tmp_path)
    result_path = tmp_path / "result.json"

    subsystem = FakeSubsystem(fail_on_spawn=2)

    monkeypatch.setitem(
        sys.modules,
        "unreal",
        _fake_unreal(subsystem),
    )

    with pytest.raises(
        RuntimeError,
        match="failed to spawn",
    ):
        import_exchange(
            str(exchange),
            str(result_path),
        )

    assert subsystem.actors == []
    assert not result_path.exists()
