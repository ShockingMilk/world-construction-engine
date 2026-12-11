"""Asset catalog data models."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class AssetRecord(BaseModel):
    """User-facing asset metadata.

    Artifact provenance and validation remain owned by ArtifactStore.
    artifact_id is only an optional reference to that record.
    """

    model_config = ConfigDict(extra="forbid")

    id: str
    project_id: str
    name: str
    description: str = ""
    category: str = "imported"
    storage_mode: Literal["project", "external"]
    relative_path: str
    media_type: str | None = None
    size_bytes: int = Field(ge=0)
    sha256: str
    tags: list[str] = Field(default_factory=list)
    metadata: dict[str, Any] = Field(default_factory=dict)
    artifact_id: str | None = None
    created_at: str
    updated_at: str
    available: bool
