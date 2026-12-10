"""World blueprint models and validation."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any, Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator

SLUG_PATTERN = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")


class RegionBlueprint(BaseModel):
    """A geographical region within a world."""

    model_config = ConfigDict(extra="forbid")

    id: str
    name: str
    biome: str
    description: str = ""
    elevation_min_m: float | None = None
    elevation_max_m: float | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)

    @field_validator("id")
    @classmethod
    def validate_id(cls, value: str) -> str:
        if not SLUG_PATTERN.fullmatch(value):
            raise ValueError(
                "Region ID must be a lowercase hyphen-separated identifier."
            )
        return value

    @field_validator("elevation_max_m")
    @classmethod
    def validate_elevation(
        cls,
        value: float | None,
        info: Any,
    ) -> float | None:
        minimum = info.data.get("elevation_min_m")

        if value is not None and minimum is not None and value < minimum:
            raise ValueError(
                "Maximum elevation cannot be lower than minimum elevation."
            )

        return value


class WorldBlueprint(BaseModel):
    """Top-level world definition."""

    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["1.0"] = "1.0"
    id: str
    name: str
    description: str = ""
    units: Literal["metric", "imperial"] = "metric"
    regions: list[RegionBlueprint] = Field(default_factory=list)
    rules: dict[str, Any] = Field(default_factory=dict)
    metadata: dict[str, Any] = Field(default_factory=dict)

    @field_validator("id")
    @classmethod
    def validate_id(cls, value: str) -> str:
        if not SLUG_PATTERN.fullmatch(value):
            raise ValueError(
                "World ID must be a lowercase hyphen-separated identifier."
            )
        return value

    @field_validator("regions")
    @classmethod
    def validate_unique_regions(
        cls,
        value: list[RegionBlueprint],
    ) -> list[RegionBlueprint]:
        identifiers = [region.id for region in value]

        if len(identifiers) != len(set(identifiers)):
            raise ValueError("Region IDs must be unique within a world.")

        return value


def load_blueprint(path: str | Path) -> WorldBlueprint:
    """Load and validate a YAML world blueprint."""

    blueprint_path = Path(path)

    try:
        with blueprint_path.open("r", encoding="utf-8") as file:
            raw_data = yaml.safe_load(file)
    except OSError as exc:
        raise OSError(f"Unable to read blueprint: {blueprint_path}") from exc

    if not isinstance(raw_data, dict):
        raise ValueError("Blueprint root must be a YAML mapping.")

    try:
        return WorldBlueprint.model_validate(raw_data)
    except ValidationError as exc:
        raise ValueError(f"Blueprint validation failed:\n{exc}") from exc