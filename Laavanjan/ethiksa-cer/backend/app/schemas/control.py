"""Pydantic schemas for Control registry items."""

from pydantic import BaseModel


class ControlRead(BaseModel):
    """A single control definition returned by the API."""

    id: str
    pillar: str
    tier: int
    auto: bool
    plugins: list[str]
    conditions: list[str]
    cer_observability: str | None = None
    supplement_prompt: str | None = None
    artefact_type_expected: str | None = None


class ControlWrite(BaseModel):
    """Payload for creating or updating a control."""

    pillar: str
    tier: int
    auto: bool
    plugins: list[str]
    conditions: list[str]
    cer_observability: str | None = None
    supplement_prompt: str | None = None
    artefact_type_expected: str | None = None
