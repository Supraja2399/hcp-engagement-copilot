"""In-memory request store, audit log, and webhook event log.

Requests are NEVER auto-executed. A request goes live only when a human
confirms AND the approval.confirmed webhook arrives.
"""
from __future__ import annotations

import itertools

from .schemas import RequestRecord, WebhookEvent

_counter = itertools.count(1)


class Store:
    def __init__(self) -> None:
        self.requests: dict[str, RequestRecord] = {}
        self.audit_log: list[str] = []
        self.webhook_log: list[WebhookEvent] = []

    def new_request_id(self) -> str:
        return f"REQ-{next(_counter):04d}"

    def create_request(self, *, action_type: str, drug: str | None,
                       payer: str | None, details: str,
                       citations: list[str]) -> RequestRecord:
        request_id = self.new_request_id()
        record = RequestRecord(
            request_id=request_id, action_type=action_type, drug=drug,
            payer=payer, details=details, status="draft",
            citations=list(citations),
            audit=[f"{request_id} created as draft (PENDING_APPROVAL)"],
        )
        self.requests[request_id] = record
        self.audit_log.append(
            f"{request_id}: {action_type} created, PENDING_APPROVAL")
        return record

    def get(self, request_id: str) -> RequestRecord | None:
        return self.requests.get(request_id)

    def submit(self, request_id: str) -> RequestRecord | None:
        record = self.requests.get(request_id)
        if record is None or record.status != "draft":
            return None
        record.status = "submitted"
        record.audit.append(f"{request_id} submitted, still PENDING_APPROVAL")
        self.audit_log.append(f"{request_id}: submitted, PENDING_APPROVAL")
        return record

    def confirm(self, request_id: str, approver: str) -> RequestRecord | None:
        record = self.requests.get(request_id)
        if record is None or record.status not in ("draft", "submitted"):
            return None
        record.status = "confirmed_pending_webhook"
        record.audit.append(
            f"{request_id} confirmed by {approver}; awaiting "
            "approval.confirmed webhook")
        self.audit_log.append(
            f"{request_id}: human-confirmed by {approver}, awaiting webhook")
        return record

    def handle_webhook(self, event: str, request_id: str) -> WebhookEvent:
        record = self.requests.get(request_id)
        if record is None:
            result = "unknown_request"
        elif event == "approval.confirmed" and record.status == "confirmed_pending_webhook":
            record.status = "live"
            record.audit.append(
                f"{request_id} went live after human confirmation + "
                "approval.confirmed webhook")
            self.audit_log.append(f"{request_id}: live")
            result = "went_live"
        elif event == "approval.confirmed":
            result = "ignored_not_confirmed"
        elif event == "approval.rejected":
            record.status = "rejected"
            record.audit.append(f"{request_id} rejected via webhook")
            self.audit_log.append(f"{request_id}: rejected")
            result = "rejected"
        else:
            result = "ignored_unknown_event"
        entry = WebhookEvent(event=event, request_id=request_id, result=result)
        self.webhook_log.append(entry)
        return entry


# Module-level default store used by the API; tests create their own.
STORE = Store()
