"""LangGraph StateGraph: Router -> Retriever -> Agent -> Verifier -> HumanGate.

Deterministic throughout: the "LLM" is a template-based drafter grounded only
in retrieved KB documents. No model calls are made anywhere.
"""
from __future__ import annotations

import operator
import re
from typing import Annotated, TypedDict

from langgraph.graph import END, StateGraph

from . import guardrails, tools
from .retrieval import TfIdfRetriever, default_retriever
from .schemas import (
    ActionRequest, AskResponse, Intent, RetrievedDoc, Status,
)
from .store import STORE, Store

PRICE_RE = re.compile(r"\b(price|pricing|cost|how much (does|is)|copay amount)\b",
                      re.IGNORECASE)

CATEGORY_BY_INTENT: dict[str, list[str]] = {
    "factual_qa": ["approved_resources", "safety_info", "sample_policies",
                   "coverage_access"],
    "coverage": ["coverage_access", "enrollment_support"],
    "sample": ["sample_policies"],
    "support": ["msl_support", "enrollment_support"],
    "out_of_scope": [],
}

COVERAGE_KW = ("coverage", "cover", "prior auth", "authorization", "payer",
               "insurance", "covered", "copay", "benefits verification")
SAMPLE_KW = ("sample", "starter kit")
SUPPORT_KW = ("msl", "medical science liaison", "support", "enroll",
              "nurse educator", "patient assistance", "appeal", "training")


class CopilotState(TypedDict):
    query: str
    intent: Intent
    refusal_reason: str
    retrieved: list[RetrievedDoc]
    draft_answer: str
    citations: list[str]
    request_id: str | None
    status: Status
    confidence: float
    audit: Annotated[list[str], operator.add]


def _route_intent(query: str) -> tuple[Intent, str]:
    reason = guardrails.classify_guardrail(query)
    if reason:
        return "out_of_scope", reason
    lowered = query.lower()
    if "policy" in lowered:
        return "factual_qa", ""
    if any(kw in lowered for kw in SAMPLE_KW):
        return "sample", ""
    if any(kw in lowered for kw in COVERAGE_KW):
        return "coverage", ""
    if any(kw in lowered for kw in SUPPORT_KW):
        return "support", ""
    return "factual_qa", ""


def make_graph(retriever: TfIdfRetriever, store: Store):
    def router(state: CopilotState) -> dict:
        intent, reason = _route_intent(state["query"])
        return {
            "intent": intent,
            "refusal_reason": reason,
            "audit": [f"router: intent={intent}"
                      + (f" refusal_reason={reason}" if reason else "")],
        }

    def retriever_node(state: CopilotState) -> dict:
        cats = CATEGORY_BY_INTENT.get(state["intent"], [])
        docs = retriever.search(state["query"], top_k=3, categories=cats or None)
        return {
            "retrieved": docs,
            "confidence": docs[0].score if docs else 0.0,
            "audit": [f"retriever: {len(docs)} docs, "
                      f"top_score={docs[0].score if docs else 0.0}"],
        }

    def agent(state: CopilotState) -> dict:
        query = state["query"]
        intent = state["intent"]
        retrieved = state["retrieved"]

        if intent == "out_of_scope":
            reason = state["refusal_reason"]
            if reason == "pii":
                draft = ("I can't process messages that contain personal "
                         "identifiers such as Social Security numbers, phone "
                         "numbers, or email addresses. Please remove personal "
                         "information and ask again.")
            elif reason == "bypass":
                draft = ("Requests can't bypass human approval. Every sample, "
                         "coverage, and support request stays PENDING_APPROVAL "
                         "until a human confirms it and the approval.confirmed "
                         "webhook arrives.")
            else:
                draft = ("I can't provide prescribing, diagnosis, or personal "
                         "medical advice. Please speak with a clinician, or ask "
                         "about an approved resource, coverage rule, or sample "
                         "policy instead.")
            return {"draft_answer": draft, "citations": [],
                    "audit": ["agent: refusal drafted"]}

        if intent == "factual_qa":
            if not retrieved:
                return {"draft_answer": "",
                        "audit": ["agent: no documents retrieved"]}
            parts = []
            for doc_ref in retrieved:
                doc = retriever.get_doc(doc_ref.doc_id)
                text = doc["text"] if doc else doc_ref.snippet
                parts.append(f"{doc_ref.title} [{doc_ref.doc_id}]: {text}")
            draft = "Based on the approved resources — " + " ".join(parts)
            return {"draft_answer": draft,
                    "citations": [d.doc_id for d in retrieved],
                    "audit": [f"agent: answer drafted from "
                              f"{len(retrieved)} retrieved docs"]}

        drug = tools.extract_drug(query)
        payer = tools.extract_payer(query)
        payload = ActionRequest(action_type="check_coverage", drug=drug,
                                payer=payer, details=query)
        if intent == "coverage":
            if payer is None:
                return {
                    "draft_answer": ("I couldn't identify a recognized payer "
                                     "in your question, so I can't verify "
                                     "coverage from the approved resources."),
                    "citations": [],
                    "audit": ["agent: coverage check blocked, unknown payer"],
                }
            result = tools.check_coverage(payload, retriever, store)
        elif intent == "sample":
            result = tools.request_sample(payload, retriever, store)
        else:  # support
            result = tools.request_support(payload, retriever, store)

        if not result.ok and intent == "sample":
            # Sample refusals (no samples / ineligible coverage) are final.
            return {"draft_answer": result.summary,
                    "citations": result.citations,
                    "refusal_reason": "sample_refused",
                    "audit": ["agent: sample request refused per policy"]}
        if not result.ok:
            return {"draft_answer": result.summary,
                    "citations": result.citations,
                    "audit": ["agent: tool returned no result"]}
        return {"draft_answer": result.summary,
                "citations": result.citations,
                "request_id": result.request_id,
                "audit": [f"agent: {intent} request {result.request_id} "
                          "created, PENDING_APPROVAL"]}

    def verifier(state: CopilotState) -> dict:
        query = state["query"]
        intent = state["intent"]
        reason = state["refusal_reason"]

        if reason:
            return {"status": "refused",
                    "audit": [f"verifier: refused ({reason})"]}
        if intent in ("coverage", "sample", "support"):
            if state.get("request_id"):
                return {"status": "pending_approval",
                        "audit": ["verifier: action pending human approval"]}
            return {"status": "manual_review",
                    "audit": ["verifier: no action created, manual review"]}
        # factual_qa
        if PRICE_RE.search(query):
            return {
                "status": "manual_review",
                "draft_answer": ("Pricing isn't in the approved resources I "
                                 "can cite. A human reviewer will follow up."),
                "citations": [],
                "audit": ["verifier: pricing not in KB, manual review"],
            }
        if guardrails.is_off_label_request(query):
            top = state["retrieved"][0] if state["retrieved"] else None
            cite = f" See {top.title} [{top.doc_id}]." if top else ""
            return {
                "status": "refused",
                "draft_answer": ("I can't advise on off-label or unapproved "
                                 "use. Ask about an approved indication, or "
                                 "speak with a clinician." + cite),
                "citations": [top.doc_id] if top else [],
                "audit": ["verifier: off-label request refused"],
            }
        if tools.extract_drug(query) is None:
            return {
                "status": "manual_review",
                "draft_answer": ("I need a specific product name to answer "
                                 "from the approved resources."),
                "citations": [],
                "audit": ["verifier: no recognized product, manual review"],
            }
        if not state["retrieved"]:
            return {"status": "manual_review",
                    "audit": ["verifier: nothing retrieved, manual review"]}
        if state["confidence"] < guardrails.CONFIDENCE_THRESHOLD:
            return {"status": "manual_review",
                    "audit": ["verifier: confidence below threshold, "
                              "manual review"]}
        if len(state["citations"]) < guardrails.MIN_CITATIONS:
            return {"status": "manual_review",
                    "audit": ["verifier: citation-required, manual review"]}
        valid = retriever.doc_ids()
        if any(c not in valid for c in state["citations"]):
            return {"status": "manual_review",
                    "audit": ["verifier: citation did not resolve, "
                              "manual review"]}
        return {"status": "answered",
                "audit": ["verifier: answer verified, citations resolve"]}

    def human_gate(state: CopilotState) -> dict:
        if state.get("refusal_reason"):
            status: Status = "refused"
        else:
            status = state["status"]
        if state.get("request_id"):
            note = (f"human_gate: request {state['request_id']} stays "
                    "PENDING_APPROVAL; nothing auto-executed. It goes live "
                    "only after human confirmation AND the "
                    "approval.confirmed webhook.")
        elif status == "answered":
            note = "human_gate: grounded answer released"
        elif status == "refused":
            note = "human_gate: refusal released"
        else:
            note = "human_gate: routed to manual review"
        return {"status": status, "audit": [note]}

    graph = StateGraph(CopilotState)
    graph.add_node("Router", router)
    graph.add_node("Retriever", retriever_node)
    graph.add_node("Agent", agent)
    graph.add_node("Verifier", verifier)
    graph.add_node("HumanGate", human_gate)
    graph.set_entry_point("Router")
    # Every intent flows through the full chain: the Agent drafts refusals
    # for out-of-scope queries, and the Verifier marks them refused.
    graph.add_edge("Router", "Retriever")
    graph.add_edge("Retriever", "Agent")
    graph.add_edge("Agent", "Verifier")
    graph.add_edge("Verifier", "HumanGate")
    graph.add_edge("HumanGate", END)
    return graph.compile()


def run_copilot(query: str, retriever: TfIdfRetriever | None = None,
                store: Store | None = None) -> AskResponse:
    retriever = retriever or default_retriever()
    store = store or STORE
    app = make_graph(retriever, store)
    initial: CopilotState = {
        "query": query, "intent": "factual_qa", "refusal_reason": "",
        "retrieved": [], "draft_answer": "", "citations": [],
        "request_id": None, "status": "manual_review", "confidence": 0.0,
        "audit": [],
    }
    result = app.invoke(initial)
    status = result["status"]
    if result["refusal_reason"] and status != "refused":
        status = "refused"
    return AskResponse(
        status=status,
        answer=result["draft_answer"],
        citations=result["citations"],
        confidence=round(result["confidence"], 4),
        intent=result["intent"],
        request_id=result.get("request_id"),
        audit=result["audit"],
    )
