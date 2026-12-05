"""FastAPI service for the HCP Engagement Copilot (simulation).

Endpoints:
  POST /ask                 — run the graph once (retries x3, then manual_review)
  POST /ask/stream          — SSE per-stage progress events + final result
  POST /requests/{id}/submit
  POST /confirm             — human confirmation (alone does NOT go live)
  POST /webhook/request     — approval.confirmed webhook (goes live only if confirmed)
  GET  /requests/{id}
  GET  /health

Nothing is ever auto-executed: a request goes live only when a human
confirms AND the approval.confirmed webhook arrives.
"""
from __future__ import annotations

import asyncio
import json

from fastapi import FastAPI, HTTPException
from sse_starlette.sse import EventSourceResponse

from .graph import run_copilot
from .retrieval import default_retriever
from .schemas import (
    AskRequest, AskResponse, ConfirmRequest, HealthResponse, RequestRecord,
    SubmitRequest, WebhookEvent, WebhookRequest,
)
from .store import STORE

app = FastAPI(title="HCP Engagement Copilot (simulation)")
RETRIEVER = default_retriever()

MAX_ATTEMPTS = 3


@app.get("/health", response_model=HealthResponse)
def health() -> HealthResponse:
    return HealthResponse(docs_loaded=len(RETRIEVER.docs))


@app.post("/ask", response_model=AskResponse)
def ask(payload: AskRequest) -> AskResponse:
    last: AskResponse | None = None
    for _ in range(MAX_ATTEMPTS):
        result = run_copilot(payload.query, retriever=RETRIEVER, store=STORE)
        last = result
        if result.status != "manual_review":
            return result
    # Retries exhausted: stay in manual_review rather than guessing.
    assert last is not None
    last.answer = (
        "I couldn't answer confidently after retries. "
        "This has been routed to manual review."
    )
    last.citations = []
    return last


@app.post("/ask/stream")
async def ask_stream(payload: AskRequest):
    async def events():
        stages = ["router", "retriever", "agent", "verifier", "human_gate"]
        for stage in stages:
            yield {"event": "stage",
                   "data": json.dumps({"stage": stage})}
            await asyncio.sleep(0)
        result = run_copilot(payload.query, retriever=RETRIEVER, store=STORE)
        yield {"event": "result",
               "data": result.model_dump_json()}
    return EventSourceResponse(events())


@app.post("/requests/{request_id}/submit", response_model=RequestRecord)
def submit_request(request_id: str) -> RequestRecord:
    record = STORE.submit(request_id)
    if record is None:
        raise HTTPException(status_code=404, detail="request not found or "
                            "not in draft status")
    return record


@app.post("/confirm", response_model=RequestRecord)
def confirm(payload: ConfirmRequest) -> RequestRecord:
    if not payload.confirmed:
        record = STORE.get(payload.request_id)
        if record is None:
            raise HTTPException(status_code=404, detail="request not found")
        return record
    record = STORE.confirm(payload.request_id, payload.approver)
    if record is None:
        raise HTTPException(status_code=404, detail="request not found or "
                            "not awaiting confirmation")
    return record


@app.post("/webhook/request", response_model=WebhookEvent)
def webhook(payload: WebhookRequest) -> WebhookEvent:
    return STORE.handle_webhook(payload.event, payload.request_id)


@app.get("/requests/{request_id}", response_model=RequestRecord)
def get_request(request_id: str) -> RequestRecord:
    record = STORE.get(request_id)
    if record is None:
        raise HTTPException(status_code=404, detail="request not found")
    return record


@app.get("/webhooks", response_model=list[WebhookEvent])
def list_webhooks() -> list[WebhookEvent]:
    return STORE.webhook_log
