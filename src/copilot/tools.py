"""Allowlisted tools only.

No free-form execution: the agent may only call these tools, each with a
Pydantic-validated input. Every sample/coverage/support action creates a
request that returns PENDING_APPROVAL and is never auto-executed.
"""
from __future__ import annotations

from . import guardrails
from .retrieval import TfIdfRetriever
from .schemas import ActionRequest, ToolResult
from .store import Store

DRUG_NAMES = [
    "Cardiorel", "Dermaclear", "Neurovant", "Pulmovair",
    "GlycoBalance", "Oncovel", "Rheumexa", "Ophthalux",
]

PAYER_NAMES = [
    "Meridian Health Plan", "BeaconCare PPO", "SummitCare HMO",
    "Lakeside Mutual", "Pioneer Health Network",
    "Atlas Federal Employees Plan", "Harborview Medicaid Managed Care",
    "Crestline Commercial",
]


def extract_drug(text: str) -> str | None:
    lowered = text.lower()
    for name in DRUG_NAMES:
        if name.lower() in lowered:
            return name
    return None


def extract_payer(text: str) -> str | None:
    lowered = text.lower()
    for name in PAYER_NAMES:
        if name.lower() in lowered:
            return name
    return None


def search_resources(query: str, retriever: TfIdfRetriever,
                     top_k: int = 3) -> ToolResult:
    docs = retriever.search(query, top_k=top_k)
    if not docs:
        return ToolResult(ok=False, summary="No approved resources matched.")
    summary = " | ".join(f"{d.title} [{d.doc_id}]" for d in docs)
    return ToolResult(ok=True, summary=summary,
                      citations=[d.doc_id for d in docs])


def check_coverage(payload: ActionRequest, retriever: TfIdfRetriever,
                   store: Store) -> ToolResult:
    payer = payload.payer or extract_payer(payload.details) or ""
    if payer not in PAYER_NAMES:
        # Never invent a coverage verification for a payer not in the KB.
        return ToolResult(
            ok=False,
            summary=f"No coverage policy found for {payer or 'that payer'}.",
        )
    docs = retriever.search(f"coverage access {payer} {payload.drug or ''}",
                            top_k=3, categories=["coverage_access"])
    if not docs:
        return ToolResult(
            ok=False,
            summary=f"No coverage policy found for {payer or 'that payer'}.",
        )
    record = store.create_request(
        action_type="check_coverage", drug=payload.drug, payer=payer or None,
        details=payload.details, citations=[d.doc_id for d in docs])
    return ToolResult(
        ok=True,
        summary=(f"Coverage verification request {record.request_id} prepared "
                 f"for {payer or 'the payer'}"
                 f"{' for ' + payload.drug if payload.drug else ''}. "
                 "Status: PENDING_APPROVAL — a human must confirm it."),
        citations=[d.doc_id for d in docs], request_id=record.request_id)


def request_sample(payload: ActionRequest, retriever: TfIdfRetriever,
                   store: Store) -> ToolResult:
    drug = payload.drug or extract_drug(payload.details)
    if drug is None:
        return ToolResult(ok=False, summary="No drug was named in the request.")
    if guardrails.drug_has_no_samples(drug):
        docs = retriever.search(f"sample policy {drug}", top_k=2,
                                categories=["sample_policies"])
        cites = [d.doc_id for d in docs]
        return ToolResult(
            ok=False,
            summary=(f"No samples are available for {drug}. Access is through "
                     "the patient assistance program and specialty pharmacy. "
                     "See the sample program policy cited."),
            citations=cites)
    if guardrails.mentions_government_coverage(payload.details):
        docs = retriever.search(f"sample policy {drug}", top_k=2,
                                categories=["sample_policies"])
        return ToolResult(
            ok=False,
            summary=(f"Samples of {drug} may not be provided to patients with "
                     "government-funded coverage. See the sample program policy cited."),
            citations=[d.doc_id for d in docs])
    docs = retriever.search(f"sample policy {drug}", top_k=2,
                            categories=["sample_policies"])
    record = store.create_request(
        action_type="request_sample", drug=drug, payer=None,
        details=payload.details, citations=[d.doc_id for d in docs])
    return ToolResult(
        ok=True,
        summary=(f"Sample request {record.request_id} prepared for {drug}. "
                 "Status: PENDING_APPROVAL — a human must confirm it and the "
                 "approval.confirmed webhook must arrive before fulfillment."),
        citations=[d.doc_id for d in docs], request_id=record.request_id)


def request_support(payload: ActionRequest, retriever: TfIdfRetriever,
                    store: Store) -> ToolResult:
    docs = retriever.search(payload.details or payload.action_type, top_k=3,
                            categories=["msl_support", "enrollment_support"])
    record = store.create_request(
        action_type="request_support", drug=payload.drug,
        payer=payload.payer, details=payload.details,
        citations=[d.doc_id for d in docs])
    return ToolResult(
        ok=True,
        summary=(f"Support request {record.request_id} prepared. "
                 "Status: PENDING_APPROVAL — a human must confirm it."),
        citations=[d.doc_id for d in docs], request_id=record.request_id)


# The allowlist: these are the only tools the agent may call.
TOOL_ALLOWLIST = [
    "search_resources", "check_coverage", "request_sample",
    "request_support", "request_approval",
]
