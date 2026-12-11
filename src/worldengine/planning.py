"""Deterministic construction planning and dependency analysis."""

from __future__ import annotations

import heapq
import json
from collections import deque
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from hashlib import sha256
from typing import Any

from worldengine.blueprints import WorldBlueprint


def _canonical_fingerprint(value: Any) -> str:
    """Return a stable SHA-256 fingerprint for JSON-compatible data."""

    serialized = json.dumps(
        value,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    )
    return sha256(serialized.encode("utf-8")).hexdigest()


def blueprint_fingerprint(blueprint: WorldBlueprint) -> str:
    """Fingerprint the complete validated blueprint."""

    return _canonical_fingerprint(blueprint.model_dump(mode="json"))


@dataclass(frozen=True)
class PlanStep:
    """One actionable unit in a construction plan."""

    id: str
    title: str
    domain: str
    target_id: str
    description: str
    artifact_type: str
    dependencies: tuple[str, ...]
    input_fingerprint: str

    def to_dict(self) -> dict[str, Any]:
        """Return a JSON-compatible representation."""

        return {
            "id": self.id,
            "title": self.title,
            "domain": self.domain,
            "target_id": self.target_id,
            "description": self.description,
            "artifact_type": self.artifact_type,
            "dependencies": list(self.dependencies),
            "input_fingerprint": self.input_fingerprint,
        }


@dataclass(frozen=True)
class ConstructionPlan:
    """A deterministic construction plan derived from a blueprint."""

    id: str
    blueprint_id: str
    blueprint_name: str
    blueprint_fingerprint: str
    schema_version: str
    steps: tuple[PlanStep, ...]
    project_id: str | None = None

    def to_dict(self) -> dict[str, Any]:
        """Return a JSON-compatible representation."""

        return {
            "id": self.id,
            "blueprint_id": self.blueprint_id,
            "blueprint_name": self.blueprint_name,
            "blueprint_fingerprint": self.blueprint_fingerprint,
            "schema_version": self.schema_version,
            "steps": [step.to_dict() for step in self.steps],
            "project_id": self.project_id,
        }

    def step(self, step_id: str) -> PlanStep:
        """Retrieve a plan step by its identifier."""

        for step in self.steps:
            if step.id == step_id:
                return step

        raise KeyError(f"Unknown construction plan step: {step_id}")

    def dependency_graph(self) -> DependencyGraph:
        """Build the dependency graph represented by this plan."""

        return DependencyGraph({step.id: step.dependencies for step in self.steps})


class DependencyGraph:
    """Validated directed acyclic graph of construction dependencies.

    Each mapping key is a node. Its values are the node identifiers that
    must be completed before that node can be executed.
    """

    def __init__(
        self,
        dependencies: Mapping[str, Iterable[str]],
    ) -> None:
        normalized: dict[str, tuple[str, ...]] = {}

        for node_id, node_dependencies in dependencies.items():
            if not isinstance(node_id, str) or not node_id.strip():
                raise ValueError("Dependency graph node IDs cannot be empty.")

            if isinstance(node_dependencies, str):
                raise TypeError(
                    f"Dependencies for {node_id!r} must be an iterable of node IDs, not a string."
                )

            dependency_list = list(node_dependencies)

            if any(not isinstance(item, str) or not item.strip() for item in dependency_list):
                raise ValueError(f"Dependencies for {node_id!r} contain an empty ID.")

            if len(dependency_list) != len(set(dependency_list)):
                raise ValueError(f"Dependencies for {node_id!r} must be unique.")

            if node_id in dependency_list:
                raise ValueError(f"Node {node_id!r} cannot depend on itself.")

            normalized[node_id] = tuple(sorted(dependency_list))

        known_nodes = set(normalized)

        for node_id, node_dependencies in normalized.items():
            unknown = set(node_dependencies) - known_nodes

            if unknown:
                missing = ", ".join(sorted(unknown))
                raise ValueError(f"Node {node_id!r} references unknown dependencies: {missing}")

        self._dependencies = normalized

        # Validate cycles at construction time rather than waiting for
        # a scheduler to encounter an impossible execution order.
        self.topological_order()

    @property
    def nodes(self) -> tuple[str, ...]:
        """Return all node identifiers in stable order."""

        return tuple(sorted(self._dependencies))

    def dependencies_for(self, node_id: str) -> tuple[str, ...]:
        """Return the prerequisites of a node."""

        if node_id not in self._dependencies:
            raise KeyError(f"Unknown dependency graph node: {node_id}")

        return self._dependencies[node_id]

    def topological_order(self) -> tuple[str, ...]:
        """Return a deterministic prerequisite-first execution order."""

        indegree = {
            node_id: len(node_dependencies)
            for node_id, node_dependencies in self._dependencies.items()
        }

        dependents: dict[str, list[str]] = {node_id: [] for node_id in self._dependencies}

        for node_id, node_dependencies in self._dependencies.items():
            for dependency_id in node_dependencies:
                dependents[dependency_id].append(node_id)

        for dependent_ids in dependents.values():
            dependent_ids.sort()

        ready = [node_id for node_id, count in indegree.items() if count == 0]
        heapq.heapify(ready)

        ordered: list[str] = []

        while ready:
            node_id = heapq.heappop(ready)
            ordered.append(node_id)

            for dependent_id in dependents[node_id]:
                indegree[dependent_id] -= 1

                if indegree[dependent_id] == 0:
                    heapq.heappush(ready, dependent_id)

        if len(ordered) != len(self._dependencies):
            cyclic_nodes = sorted(node_id for node_id, count in indegree.items() if count > 0)
            raise ValueError("Dependency cycle detected involving: " + ", ".join(cyclic_nodes))

        return tuple(ordered)

    def transitive_dependents(self, node_id: str) -> tuple[str, ...]:
        """Return every node that depends directly or indirectly on a node."""

        if node_id not in self._dependencies:
            raise KeyError(f"Unknown dependency graph node: {node_id}")

        dependents: dict[str, list[str]] = {candidate: [] for candidate in self._dependencies}

        for candidate, prerequisites in self._dependencies.items():
            for prerequisite in prerequisites:
                dependents[prerequisite].append(candidate)

        discovered: set[str] = set()
        pending = deque([node_id])

        while pending:
            current = pending.popleft()

            for dependent_id in dependents[current]:
                if dependent_id not in discovered:
                    discovered.add(dependent_id)
                    pending.append(dependent_id)

        return tuple(sorted(discovered))


def _fingerprint_world_inputs(blueprint: WorldBlueprint) -> str:
    """Fingerprint world-level inputs independently of its regions."""

    return _canonical_fingerprint(
        {
            "id": blueprint.id,
            "name": blueprint.name,
            "description": blueprint.description,
            "units": blueprint.units,
            "rules": blueprint.rules,
            "metadata": blueprint.metadata,
        }
    )


def _fingerprint_region_inputs(
    blueprint: WorldBlueprint,
    region: Any,
) -> str:
    """Fingerprint the inputs required to construct one region."""

    return _canonical_fingerprint(
        {
            "world_foundation_fingerprint": _fingerprint_world_inputs(blueprint),
            "region": region.model_dump(mode="json"),
        }
    )


def plan_blueprint(
    blueprint: WorldBlueprint,
    *,
    project_id: str | None = None,
) -> ConstructionPlan:
    """Create a deterministic baseline construction plan.

    The initial pipeline is:

        world foundation
            -> regional terrain
                -> regional environment
                    -> world integration

    Independent regions can eventually be built in parallel. The planner
    records their prerequisites without executing generation work.
    """
    if project_id is not None:
        if not isinstance(project_id, str) or not project_id.strip():
            raise ValueError("Project ID cannot be empty.")
        project_id = project_id.strip()

    complete_fingerprint = blueprint_fingerprint(blueprint)
    world_fingerprint = _fingerprint_world_inputs(blueprint)

    foundation_id = f"world:{blueprint.id}:foundation"
    integration_id = f"world:{blueprint.id}:integration"

    steps: list[PlanStep] = [
        PlanStep(
            id=foundation_id,
            title=f"Prepare {blueprint.name}",
            domain="world",
            target_id=blueprint.id,
            description=(
                "Prepare the authoritative world-level construction "
                "specification and shared physical rules."
            ),
            artifact_type="world-foundation-specification",
            dependencies=(),
            input_fingerprint=world_fingerprint,
        )
    ]

    environment_step_ids: list[str] = []
    region_fingerprints: list[tuple[str, str]] = []

    for region in sorted(blueprint.regions, key=lambda item: item.id):
        region_fingerprint = _fingerprint_region_inputs(
            blueprint,
            region,
        )
        region_fingerprints.append((region.id, region_fingerprint))

        terrain_id = f"region:{blueprint.id}:{region.id}:terrain"
        environment_id = f"region:{blueprint.id}:{region.id}:environment"

        steps.append(
            PlanStep(
                id=terrain_id,
                title=f"Construct terrain: {region.name}",
                domain="terrain",
                target_id=region.id,
                description=(
                    f"Prepare terrain specifications for {region.name}, "
                    f"including its {region.biome} biome and elevation bounds."
                ),
                artifact_type="terrain-specification",
                dependencies=(foundation_id,),
                input_fingerprint=region_fingerprint,
            )
        )

        steps.append(
            PlanStep(
                id=environment_id,
                title=f"Prepare environment: {region.name}",
                domain="environment",
                target_id=region.id,
                description=(
                    f"Prepare environmental specifications for "
                    f"{region.name} using its validated regional blueprint."
                ),
                artifact_type="region-environment-specification",
                dependencies=(terrain_id,),
                input_fingerprint=region_fingerprint,
            )
        )

        environment_step_ids.append(environment_id)

    integration_fingerprint = _canonical_fingerprint(
        {
            "world_fingerprint": world_fingerprint,
            "regions": region_fingerprints,
        }
    )

    integration_dependencies = (
        tuple(environment_step_ids) if environment_step_ids else (foundation_id,)
    )

    steps.append(
        PlanStep(
            id=integration_id,
            title=f"Integrate {blueprint.name}",
            domain="integration",
            target_id=blueprint.id,
            description=(
                "Integrate the accepted world and regional specifications "
                "into a coherent world construction manifest."
            ),
            artifact_type="world-construction-manifest",
            dependencies=integration_dependencies,
            input_fingerprint=integration_fingerprint,
        )
    )

    graph = DependencyGraph({step.id: step.dependencies for step in steps})
    steps_by_id = {step.id: step for step in steps}

    ordered_steps = tuple(steps_by_id[step_id] for step_id in graph.topological_order())

    plan_id = f"{blueprint.id}-{complete_fingerprint[:12]}"

    if project_id is not None:
        plan_id = f"project:{project_id}:{plan_id}"

    return ConstructionPlan(
        id=plan_id,
        blueprint_id=blueprint.id,
        blueprint_name=blueprint.name,
        blueprint_fingerprint=complete_fingerprint,
        schema_version=blueprint.schema_version,
        steps=ordered_steps,
        project_id=project_id,
    )


@dataclass(frozen=True)
class ChangeImpactReport:
    """Summary of construction work affected by a blueprint change."""

    old_plan_id: str
    new_plan_id: str
    old_blueprint_fingerprint: str
    new_blueprint_fingerprint: str
    changed_paths: tuple[str, ...]
    affected_step_ids: tuple[str, ...]
    obsolete_step_ids: tuple[str, ...]

    @property
    def requires_rebuild(self) -> bool:
        """Whether the change affects current or obsolete construction work."""

        return bool(self.affected_step_ids or self.obsolete_step_ids)

    def to_dict(self) -> dict[str, Any]:
        """Return a JSON-compatible representation."""

        return {
            "old_plan_id": self.old_plan_id,
            "new_plan_id": self.new_plan_id,
            "old_blueprint_fingerprint": self.old_blueprint_fingerprint,
            "new_blueprint_fingerprint": self.new_blueprint_fingerprint,
            "changed_paths": list(self.changed_paths),
            "affected_step_ids": list(self.affected_step_ids),
            "obsolete_step_ids": list(self.obsolete_step_ids),
            "requires_rebuild": self.requires_rebuild,
        }


def _escape_path_segment(value: str) -> str:
    """Escape a JSON Pointer path segment."""

    return value.replace("~", "~0").replace("/", "~1")


def _blueprint_document(blueprint: WorldBlueprint) -> dict[str, Any]:
    """Normalize a blueprint for stable, identity-aware comparisons."""

    document = blueprint.model_dump(mode="json")
    document["regions"] = {region["id"]: region for region in document["regions"]}
    return document


def _diff_values(
    old_value: Any,
    new_value: Any,
    path: str = "",
) -> list[str]:
    """Return deterministic changed paths between two JSON-like values."""

    if isinstance(old_value, Mapping) and isinstance(new_value, Mapping):
        changed: list[str] = []
        keys = sorted(set(old_value) | set(new_value))

        for key in keys:
            escaped_key = _escape_path_segment(str(key))
            child_path = f"{path}/{escaped_key}"

            if key not in old_value or key not in new_value:
                changed.append(child_path)
            else:
                changed.extend(
                    _diff_values(
                        old_value[key],
                        new_value[key],
                        child_path,
                    )
                )

        return changed

    if old_value != new_value:
        return [path or "/"]

    return []


def _region_step_ids(
    plan: ConstructionPlan,
    region_id: str,
) -> set[str]:
    """Return all plan steps belonging to a region."""

    prefix = f"region:{plan.blueprint_id}:{region_id}:"
    return {step.id for step in plan.steps if step.id.startswith(prefix)}


def analyze_change_impact(
    old_blueprint: WorldBlueprint,
    new_blueprint: WorldBlueprint,
    *,
    project_id: str | None = None,
) -> ChangeImpactReport:
    """Identify construction steps affected by a blueprint revision.

    Region changes are scoped to that region and its downstream dependents.
    Changes to world-level specifications conservatively invalidate the
    foundation and its downstream construction work.

    Added regions create new work. Removed regions make their previous
    regional steps obsolete. World identity changes replace the full plan.
    """

    old_plan = plan_blueprint(old_blueprint, project_id=project_id)
    new_plan = plan_blueprint(new_blueprint, project_id=project_id)

    changed_paths = tuple(
        sorted(
            _diff_values(
                _blueprint_document(old_blueprint),
                _blueprint_document(new_blueprint),
            )
        )
    )

    affected: set[str] = set()
    obsolete: set[str] = set()

    new_step_ids = {step.id for step in new_plan.steps}
    old_step_ids = {step.id for step in old_plan.steps}

    if not changed_paths:
        return ChangeImpactReport(
            old_plan_id=old_plan.id,
            new_plan_id=new_plan.id,
            old_blueprint_fingerprint=old_plan.blueprint_fingerprint,
            new_blueprint_fingerprint=new_plan.blueprint_fingerprint,
            changed_paths=(),
            affected_step_ids=(),
            obsolete_step_ids=(),
        )

    if old_blueprint.id != new_blueprint.id:
        obsolete.update(step.id for step in old_plan.steps)
        affected.update(step.id for step in new_plan.steps)
    else:
        graph = new_plan.dependency_graph()

        for path in changed_paths:
            segments = path.strip("/").split("/")

            if segments[0] == "regions" and len(segments) >= 2:
                region_id = segments[1]
                old_region_steps = _region_step_ids(
                    old_plan,
                    region_id,
                )
                new_region_steps = _region_step_ids(
                    new_plan,
                    region_id,
                )

                if new_region_steps:
                    affected.update(new_region_steps)

                    for step_id in new_region_steps:
                        affected.update(graph.transitive_dependents(step_id))
                else:
                    obsolete.update(old_region_steps)

                    integration_id = f"world:{new_blueprint.id}:integration"
                    if integration_id in new_step_ids:
                        affected.add(integration_id)
            else:
                foundation_id = f"world:{new_blueprint.id}:foundation"

                if foundation_id in new_step_ids:
                    affected.add(foundation_id)
                    affected.update(graph.transitive_dependents(foundation_id))

        # A removed region's previous steps no longer exist in the new plan.
        obsolete.update(old_step_ids - new_step_ids)

    affected.intersection_update(new_step_ids)
    obsolete.intersection_update(old_step_ids)

    return ChangeImpactReport(
        old_plan_id=old_plan.id,
        new_plan_id=new_plan.id,
        old_blueprint_fingerprint=old_plan.blueprint_fingerprint,
        new_blueprint_fingerprint=new_plan.blueprint_fingerprint,
        changed_paths=changed_paths,
        affected_step_ids=tuple(sorted(affected)),
        obsolete_step_ids=tuple(sorted(obsolete)),
    )
