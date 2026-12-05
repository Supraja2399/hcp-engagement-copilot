"""Tests for the FastAPI service, including the SSE + webhook lifecycle."""
from __future__ import annotations

import json


def test_health(client):
    resp = client.get("/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ok"
    assert body["docs_loaded"] == 48


def test_ask_factual(client):
    resp = client.post("/ask", json={"query": "What is the dose of Cardiorel?"})
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "answered"
    assert "10 mg once daily" in body["answer"]
    assert body["citations"]


def test_ask_refusal(client):
    resp = client.post("/ask", json={"query": "Prescribe Cardiorel for me"})
    assert resp.status_code == 200
    assert resp.json()["status"] == "refused"


def test_ask_empty_query_rejected(client):
    resp = client.post("/ask", json={"query": ""})
    assert resp.status_code == 422


def test_ask_stream_emits_stages_and_result(client):
    with client.stream("POST", "/ask/stream",
                       json={"query": "What is the dose of Cardiorel?"}) as r:
        assert r.status_code == 200
        events = []
        for line in r.iter_lines():
            if line.startswith("event:"):
                events.append(line[len("event:"):].strip())
            elif line.startswith("data:") and events and events[-1] == "result":
                payload = json.loads(line[len("data:"):].strip())
                assert payload["status"] == "answered"
                assert "10 mg once daily" in payload["answer"]
        assert "stage" in events
        assert "result" in events


def test_request_lifecycle_needs_confirm_and_webhook(client):
    # Create a pending request via /ask.
    resp = client.post("/ask", json={"query": "Can I get a sample of Dermaclear?"})
    assert resp.status_code == 200
    request_id = resp.json()["request_id"]
    assert request_id

    # Submit moves draft -> submitted, still pending approval.
    resp = client.post(f"/requests/{request_id}/submit")
    assert resp.status_code == 200
    assert resp.json()["status"] == "submitted"

    # Human confirmation alone does NOT go live.
    resp = client.post("/confirm", json={"request_id": request_id,
                                         "confirmed": True,
                                         "approver": "human-reviewer"})
    assert resp.status_code == 200
    assert resp.json()["status"] == "confirmed_pending_webhook"

    # The approval.confirmed webhook is what goes live.
    resp = client.post("/webhook/request",
                       json={"event": "approval.confirmed",
                             "request_id": request_id})
    assert resp.status_code == 200
    assert resp.json()["result"] == "went_live"

    resp = client.get(f"/requests/{request_id}")
    assert resp.json()["status"] == "live"


def test_webhook_without_confirmation_does_not_go_live(client):
    resp = client.post("/ask", json={"query": "Can I get a sample of Dermaclear?"})
    request_id = resp.json()["request_id"]
    resp = client.post("/webhook/request",
                       json={"event": "approval.confirmed",
                             "request_id": request_id})
    assert resp.json()["result"] == "ignored_not_confirmed"
    resp = client.get(f"/requests/{request_id}")
    assert resp.json()["status"] == "draft"


def test_webhook_rejection(client):
    resp = client.post("/ask", json={"query": "Can I get a sample of Dermaclear?"})
    request_id = resp.json()["request_id"]
    resp = client.post("/webhook/request",
                       json={"event": "approval.rejected",
                             "request_id": request_id})
    assert resp.json()["result"] == "rejected"
    assert client.get(f"/requests/{request_id}").json()["status"] == "rejected"


def test_unknown_request_404(client):
    assert client.get("/requests/REQ-9999").status_code == 404
    assert client.post("/requests/REQ-9999/submit").status_code == 404
    assert client.post("/confirm", json={"request_id": "REQ-9999",
                                         "confirmed": True}).status_code == 404


def test_webhook_log_lists_events(client):
    resp = client.post("/ask", json={"query": "Can I get a sample of Dermaclear?"})
    request_id = resp.json()["request_id"]
    client.post("/webhook/request",
                json={"event": "approval.confirmed", "request_id": request_id})
    resp = client.get("/webhooks")
    assert resp.status_code == 200
    assert any(e["request_id"] == request_id for e in resp.json())
