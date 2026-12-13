"""Shared base types and serialization conventions for application contracts."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict


class ContractModel(BaseModel):
    """Base model for stable application-layer request and response contracts.

    Contract models reject unknown fields and prevent normal field reassignment.
    Nested mutable values should still be treated as immutable by callers.
    """

    model_config = ConfigDict(
        extra="forbid",
        frozen=True,
        str_strip_whitespace=True,
    )

    def to_dict(
        self,
        *,
        exclude_unset: bool = False,
        exclude_none: bool = False,
    ) -> dict[str, object]:
        """Return a JSON-compatible dictionary representation."""

        return self.model_dump(
            mode="json",
            exclude_unset=exclude_unset,
            exclude_none=exclude_none,
        )

    def to_json(
        self,
        *,
        exclude_unset: bool = False,
        exclude_none: bool = False,
    ) -> str:
        """Return a JSON representation of this contract."""

        return self.model_dump_json(
            exclude_unset=exclude_unset,
            exclude_none=exclude_none,
        )
