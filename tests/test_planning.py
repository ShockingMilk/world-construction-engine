"""Construction planning, dependency graph, and impact analysis tests."""

from __future__ import annotations

from pathlib import Path

import pytest

from worldengine.blueprints import WorldBlueprint, load_blueprint
from worldengine.cli import main
from worldengine.planning import (
    DependencyGraph,
    analyze_change_impact,
    blueprint_fingerprint,
    plan_blueprint,
)


def _blueprint(
    *,
    name: str = "Test World",
    biome: str = "forest",
    second_biome: str = "grassland",
) -> WorldBlueprint:
    return WorldBlueprint.model_validate(
        {
            "schema_version": "1.0",
            "id": "test-world",
            "name": name,
            "units": "metric",
            "rules": {"gravity_m_s2": 9.81},
            "regions": [
                {
                    "id": "northern-region",
                    "name": "Northern Region",
                    "biome": biome,
                    "elevation_min_m": 100,
                    "elevation_max_m": 900,
                },
                {
                    "id": "southern-region",
                    "name": "Southern Region",
                    "biome": second_biome,
                    "elevation_min_m": 50,
                    "elevation_max_m": 500,
                },
            ],
        }
    )


def test_blueprint_fingerprint_is_deterministic() -> None:
    first = _blueprint()
    second = _blueprint()

    assert blueprint_fingerprint(first) == blueprint_fingerprint(second)


def test_blueprint_fingerprint_changes_with_specification() -> None:
    original = _blueprint()
    changed = _blueprint(name="Revised World")

    assert blueprint_fingerprint(original) != blueprint_fingerprint(changed)


def test_plan_is_deterministic() -> None:
    first = plan_blueprint(_blueprint())
    second = plan_blueprint(_blueprint())

    assert first.id == second.id
    assert first.to_dict() == second.to_dict()


def test_plan_contains_expected_construction_stages() -> None:
    plan = plan_blueprint(_blueprint())

    step_ids = {step.id for step in plan.steps}

    assert "world:test-world:foundation" in step_ids
    assert "region:test-world:northern-region:terrain" in step_ids
    assert "region:test-world:northern-region:environment" in step_ids
    assert "region:test-world:southern-region:terrain" in step_ids
    assert "region:test-world:southern-region:environment" in step_ids
    assert "world:test-world:integration" in step_ids
    assert len(plan.steps) == 6


def test_plan_orders_dependencies_before_dependents() -> None:
    plan = plan_blueprint(_blueprint())
    positions = {step.id: index for index, step in enumerate(plan.steps)}

    for step in plan.steps:
        for dependency_id in step.dependencies:
            assert positions[dependency_id] < positions[step.id]


def test_dependency_graph_topological_order() -> None:
    graph = DependencyGraph(
        {
            "foundation": (),
            "terrain": ("foundation",),
            "environment": ("terrain",),
            "integration": ("environment",),
        }
    )

    assert graph.topological_order() == (
        "foundation",
        "terrain",
        "environment",
        "integration",
    )


def test_dependency_graph_supports_independent_branches() -> None:
    graph = DependencyGraph(
        {
            "foundation": (),
            "north": ("foundation",),
            "south": ("foundation",),
            "integration": ("north", "south"),
        }
    )

    order = graph.topological_order()

    assert order[0] == "foundation"
    assert order[-1] == "integration"
    assert set(order) == {"foundation", "north", "south", "integration"}


def test_dependency_graph_rejects_unknown_dependency() -> None:
    with pytest.raises(ValueError, match="unknown dependencies"):
        DependencyGraph(
            {
                "terrain": ("missing-foundation",),
            }
        )


def test_dependency_graph_rejects_self_dependency() -> None:
    with pytest.raises(ValueError, match="cannot depend on itself"):
        DependencyGraph(
            {
                "terrain": ("terrain",),
            }
        )


def test_dependency_graph_rejects_duplicate_dependencies() -> None:
    with pytest.raises(ValueError, match="must be unique"):
        DependencyGraph(
            {
                "foundation": (),
                "terrain": ("foundation", "foundation"),
            }
        )


def test_dependency_graph_detects_cycles() -> None:
    with pytest.raises(ValueError, match="Dependency cycle"):
        DependencyGraph(
            {
                "first": ("second",),
                "second": ("first",),
            }
        )


def test_transitive_dependents_include_all_downstream_nodes() -> None:
    graph = DependencyGraph(
        {
            "foundation": (),
            "terrain": ("foundation",),
            "environment": ("terrain",),
            "integration": ("environment",),
        }
    )

    assert graph.transitive_dependents("foundation") == (
        "environment",
        "integration",
        "terrain",
    )


def test_region_change_only_affects_that_region_and_integration() -> None:
    original = _blueprint()
    changed = _blueprint(biome="tundra")

    report = analyze_change_impact(original, changed)

    assert report.requires_rebuild is True
    assert "region:test-world:northern-region:terrain" in (report.affected_step_ids)
    assert "region:test-world:northern-region:environment" in (report.affected_step_ids)
    assert "world:test-world:integration" in report.affected_step_ids

    assert "region:test-world:southern-region:terrain" not in (report.affected_step_ids)
    assert "region:test-world:southern-region:environment" not in (report.affected_step_ids)


def test_world_level_change_affects_all_construction_steps() -> None:
    original = _blueprint()
    changed = _blueprint(name="Revised World")

    report = analyze_change_impact(original, changed)
    new_plan = plan_blueprint(changed)

    assert set(report.affected_step_ids) == {step.id for step in new_plan.steps}


def test_unchanged_blueprints_have_no_impact() -> None:
    report = analyze_change_impact(
        _blueprint(),
        _blueprint(),
    )

    assert report.changed_paths == ()
    assert report.affected_step_ids == ()
    assert report.obsolete_step_ids == ()
    assert report.requires_rebuild is False


def test_added_region_creates_new_work() -> None:
    original = _blueprint()
    changed = WorldBlueprint.model_validate(
        {
            **original.model_dump(mode="json"),
            "regions": [region.model_dump(mode="json") for region in original.regions]
            + [
                {
                    "id": "eastern-region",
                    "name": "Eastern Region",
                    "biome": "desert",
                }
            ],
        }
    )

    report = analyze_change_impact(original, changed)

    assert "region:test-world:eastern-region:terrain" in (report.affected_step_ids)
    assert "region:test-world:eastern-region:environment" in (report.affected_step_ids)
    assert "world:test-world:integration" in report.affected_step_ids


def test_removed_region_marks_old_steps_obsolete() -> None:
    original = _blueprint()
    changed = WorldBlueprint.model_validate(
        {
            **original.model_dump(mode="json"),
            "regions": [
                original.regions[0].model_dump(mode="json"),
            ],
        }
    )

    report = analyze_change_impact(original, changed)

    assert "region:test-world:southern-region:terrain" in (report.obsolete_step_ids)
    assert "region:test-world:southern-region:environment" in (report.obsolete_step_ids)
    assert "world:test-world:integration" in report.affected_step_ids


def test_world_identity_change_replaces_entire_plan() -> None:
    original = _blueprint()
    changed = WorldBlueprint.model_validate(
        {
            **original.model_dump(mode="json"),
            "id": "replacement-world",
        }
    )

    report = analyze_change_impact(original, changed)
    old_plan = plan_blueprint(original)
    new_plan = plan_blueprint(changed)

    assert set(report.obsolete_step_ids) == {step.id for step in old_plan.steps}
    assert set(report.affected_step_ids) == {step.id for step in new_plan.steps}


def test_plan_cli_prints_json(
    project_root: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    blueprint_path = project_root / "examples" / "blueprints" / "minimal-world.yaml"

    result = main(["plan", str(blueprint_path)])

    assert result == 0

    import json

    output = json.loads(capsys.readouterr().out)
    assert output["blueprint_id"] == "example-world"
    assert output["steps"]


def test_plan_cli_writes_output_file(
    project_root: Path,
    tmp_path: Path,
) -> None:
    blueprint_path = project_root / "examples" / "blueprints" / "minimal-world.yaml"
    output_path = tmp_path / "plans" / "example-plan.json"

    result = main(
        [
            "plan",
            str(blueprint_path),
            "--output",
            str(output_path),
        ]
    )

    assert result == 0
    assert output_path.is_file()

    import json

    data = json.loads(output_path.read_text(encoding="utf-8"))
    assert data["blueprint_id"] == "example-world"


def test_impact_cli_prints_json(
    project_root: Path,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    original_path = project_root / "examples" / "blueprints" / "minimal-world.yaml"
    original = load_blueprint(original_path)

    changed_data = original.model_dump(mode="json")
    changed_data["name"] = "Revised Example World"

    changed_path = tmp_path / "changed-world.yaml"
    changed_path.write_text(
        __import__("yaml").safe_dump(changed_data, sort_keys=False),
        encoding="utf-8",
    )

    result = main(
        [
            "impact",
            str(original_path),
            str(changed_path),
        ]
    )

    assert result == 0

    import json

    report = json.loads(capsys.readouterr().out)
    assert report["requires_rebuild"] is True
    assert report["affected_step_ids"]
