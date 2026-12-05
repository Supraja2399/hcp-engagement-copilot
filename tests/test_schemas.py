"""Tests for Pydantic v2 schema validation."""
from __future__ import annotations

import pytest
from pydantic import ValidationError

from copilot.schemas import (
    ActionRequest, AskRequest, ConfirmRequest, WebhookRequest,
)


def test_ask_request_requires_nonempty_query():
    with pytest.raises(ValidationError):
        AskRequest(query="")
    assert AskRequest(query="hello").query == "hello"


def test_ask_request_rejects_oversize_query():
    with pytest.raises(ValidationError):
        AskRequest(query="x" * 2001)


def test_action_request_validates_action_type():
    with pytest.raises(ValidationError):
        ActionRequest(action_type="delete_everything", details="x")
    ok = ActionRequest(action_type="request_sample", drug="Cardiorel",
                       details="sample please")
    assert ok.drug == "Cardiorel"


def test_confirm_request_requires_request_id():
    with pytest.raises(ValidationError):
        ConfirmRequest(request_id="", confirmed=True)


def test_webhook_request_requires_event_and_id():
    with pytest.raises(ValidationError):
        WebhookRequest(event="", request_id="REQ-0001")
    with pytest.raises(ValidationError):
        WebhookRequest(event="approval.confirmed", request_id="")
