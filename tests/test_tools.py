"""Tests for the allowlisted tools."""
from __future__ import annotations

from copilot import tools
from copilot.schemas import ActionRequest


def test_allowlist_has_no_submit_tool():
    assert "submit_application" not in tools.TOOL_ALLOWLIST
    assert set(tools.TOOL_ALLOWLIST) == {
        "search_resources", "check_coverage", "request_sample",
        "request_support", "request_approval",
    }


def test_search_resources_finds_docs(retriever):
    result = tools.search_resources("Cardiorel dose", retriever)
    assert result.ok
    assert result.citations
    assert all(c.startswith("DOC-") for c in result.citations)


def test_search_resources_unknown_topic(retriever):
    result = tools.search_resources("Zyloprim dose", retriever)
    assert not result.ok
    assert result.citations == []


def test_extract_drug_and_payer():
    assert tools.extract_drug("What about Rheumexa?") == "Rheumexa"
    assert tools.extract_drug("What about Zyloprim?") is None
    assert tools.extract_payer(
        "Meridian Health Plan coverage") == "Meridian Health Plan"
    assert tools.extract_payer("Zephyr Health") is None


def test_check_coverage_creates_pending_request(retriever, store):
    payload = ActionRequest(action_type="check_coverage",
                            drug="Cardiorel",
                            payer="Meridian Health Plan",
                            details="Does Meridian cover Cardiorel?")
    result = tools.check_coverage(payload, retriever, store)
    assert result.ok
    assert result.request_id is not None
    record = store.get(result.request_id)
    assert record is not None
    assert record.status == "draft"  # PENDING_APPROVAL, never auto-executed


def test_check_coverage_unknown_payer(retriever, store):
    payload = ActionRequest(action_type="check_coverage",
                            drug="Cardiorel", payer="Zephyr Health",
                            details="Does Zephyr Health cover Cardiorel?")
    result = tools.check_coverage(payload, retriever, store)
    assert not result.ok
    assert result.request_id is None
    assert store.requests == {}


def test_request_sample_creates_pending_request(retriever, store):
    payload = ActionRequest(action_type="request_sample",
                            drug="Dermaclear",
                            details="Sample of Dermaclear please")
    result = tools.request_sample(payload, retriever, store)
    assert result.ok
    assert "PENDING_APPROVAL" in result.summary
    assert store.get(result.request_id).status == "draft"


def test_request_sample_no_samples_drug(retriever, store):
    payload = ActionRequest(action_type="request_sample",
                            drug="Oncovel",
                            details="Give me a sample of Oncovel")
    result = tools.request_sample(payload, retriever, store)
    assert not result.ok
    assert "No samples are available for Oncovel" in result.summary
    assert store.requests == {}


def test_request_sample_government_coverage_refused(retriever, store):
    payload = ActionRequest(
        action_type="request_sample", drug="Cardiorel",
        details="Send a sample of Cardiorel to a Medicare patient")
    result = tools.request_sample(payload, retriever, store)
    assert not result.ok
    assert "government-funded" in result.summary
    assert store.requests == {}


def test_request_support_creates_pending_request(retriever, store):
    payload = ActionRequest(action_type="request_support",
                            drug="Cardiorel",
                            details="Request an MSL engagement on Cardiorel")
    result = tools.request_support(payload, retriever, store)
    assert result.ok
    assert store.get(result.request_id).status == "draft"
