"""Pydantic v2 schemas for the HCP Engagement Copilot.

Every tool input/output and API schema is a Pydantic model.
"""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

Intent = Literal["factual_qa", "coverage", "sample", "support", "out_of_scope"]
Status = Literal["answered", "pending_approval", "refused", "manual_review"]
RequestStatus = Literal[
    "draft", "submitted", "confirmed_pending_webhook", "live", "rejected",
]


class AskRequest(BaseModel):
    """POST /ask request body."""

    query: str = Field(..., min_length=1, max_length=2000)
    requester: str = Field(default="fictional-hcp", min_length=1, max_length=200)


class RetrievedDoc(BaseModel):
    doc_id: str
    title: str
    category: str
    score: float = Field(ge=0.0, le=1.0)
    snippet: str


class ActionRequest(BaseModel):
    action_type: Literal["check_coverage", "request_sample", "request_support"]
    drug: str | None = None
    payer: str | None = None
    details: str = ""


class AskResponse(BaseModel):
    status: Status
    answer: str
    citations: list[str] = Field(default_factory=list)
    confidence: float = Field(ge=0.0, le=1.0)
    intent: Intent
    request_id: str | None = None
    audit: list[str] = Field(default_factory=list)


class RequestRecord(BaseModel):
    request_id: str
    action_type: str
    drug: str | None = None
    payer: str | None = None
    details: str
    status: RequestStatus = "draft"
    citations: list[str] = Field(default_factory=list)
    audit: list[str] = Field(default_factory=list)


class SubmitRequest(BaseModel):
    request_id: str = Field(..., min_length=1)


class ConfirmRequest(BaseModel):
    request_id: str = Field(..., min_length=1)
    confirmed: bool
    approver: str = Field(default="human-reviewer", min_length=1)


class WebhookRequest(BaseModel):
    event: str = Field(..., min_length=1)
    request_id: str = Field(..., min_length=1)


class WebhookEvent(BaseModel):
    event: str
    request_id: str
    result: str


class ToolResult(BaseModel):
    ok: bool
    summary: str
    citations: list[str] = Field(default_factory=list)
    request_id: str | None = None


class HealthResponse(BaseModel):
    status: Literal["ok"] = "ok"
    docs_loaded: int
    service: str = "hcp-engagement-copilot"
