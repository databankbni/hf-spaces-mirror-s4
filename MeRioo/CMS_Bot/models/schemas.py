"""
Pydantic models for PDF Generator request/response schemas.
"""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ConfigDict, Field


# ── Inbound: POST /generate ─────────────────────────────────────────────

class GenerateRequest(BaseModel):
    """Request to generate PDF(s) for a given task_id."""

    task_id: str = Field(..., description="PDF Task ID (PDF_XXXXXXXX)")


# ── Outbound: POST /webhook/pdf-result (callback to bot) ───────────────

class PDFResultPart(BaseModel):
    """One generated PDF file."""

    part_id: str = Field(..., description="Part ID matching the original request")
    pdf_bytes: str = Field(..., description="Base64-encoded PDF bytes")


class PDFCallbackRequest(BaseModel):
    """Notification payload sent to the bot after PDF generation.

    Carries only the task ID — the bot fetches the full detail
    (task_type, room_id, parts, results) from the backend itself.
    """

    task_id: str = Field(..., description="PDF Task ID")


# ── Backend response models ─────────────────────────────────────────────

class PDFTaskPart(BaseModel):
    """A delivery target part from the backend."""

    part_id: str
    viewer_role: str
    recipient_discord_id: str
    recipient_name: str = ""
    embed_title: str = ""
    embed_description: str = ""
    filename: str = "Document.pdf"


class PDFTaskData(BaseModel):
    """Rendering data returned by the backend for a PDF Task."""

    model_config = ConfigDict(extra="allow")

    task_id: str
    task_type: str  # transcript | agreement | signed_agreement
    room_id: str = ""

    # Transcript fields
    client_name: str = ""
    freelancer_name: str = ""
    client_avatar_url: str = ""
    freelancer_avatar_url: str = ""
    messages: list[dict[str, Any]] = Field(default_factory=list)
    viewer_role: str = ""

    # Agreement fields
    payload: dict[str, Any] | None = None

    # Shared resources
    watermark_b64: str = ""
    logo_b64: str = ""

    # Metadata
    generated_on: str = ""
    transcript_id: str = ""


class PDFTaskDetail(BaseModel):
    """Full task detail returned by the backend (for callback delivery)."""

    task_id: str
    task_type: str
    status: str
    room_id: str = ""
    parts: list[PDFTaskPart] = Field(default_factory=list)
    result: dict[str, Any] | None = None
    results: list[dict[str, Any]] | None = None
