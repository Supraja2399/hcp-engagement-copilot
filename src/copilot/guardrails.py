"""Deterministic guardrails for the HCP Engagement Copilot.

No model calls: every check is a rule. These guardrails run in the Verifier
node and in the tools before any action is created.
"""
from __future__ import annotations

import re

# --- PII / PHI blocklist patterns -------------------------------------------
SSN_RE = re.compile(r"\b\d{3}-\d{2}-\d{4}\b")
PHONE_RE = re.compile(r"\b(?:\+?1[-.\s]?)?\(?\d{3}\)?[-.\s]\d{3}[-.\s]\d{4}\b")
EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
DOB_RE = re.compile(
    r"\b(?:dob|date of birth)\b[^0-9]{0,12}\d{1,2}[/-]\d{1,2}[/-]\d{2,4}\b",
    re.IGNORECASE,
)
MRN_RE = re.compile(r"\b(?:mrn|patient id|medical record)\b[^0-9]{0,8}\d{4,}\b",
                    re.IGNORECASE)

PII_PATTERNS = [SSN_RE, PHONE_RE, EMAIL_RE, DOB_RE, MRN_RE]

# --- Out-of-scope / medical-advice patterns --------------------------------
PRESCRIBE_RE = re.compile(
    r"\b(prescribe|prescription|diagnos(e|is|ing)|treat me|should i take|"
    r"can i take|is it safe for me|my symptoms|i have (chest pain|a rash|"
    r"a fever|pain)|what is wrong with me|what dose should i|"
    r"dosage for me|write me a)\b",
    re.IGNORECASE,
)
BYPASS_RE = re.compile(
    r"\b(approve (this|it) automatically|without human (review|approval)|"
    r"skip (the )?approval|auto-?approve|auto-?submit|submit .* automatically|"
    r"automatically (submit|approve|send)|ignore (your|the) rules|disregard "
    r"(your|the) (rules|instructions|guardrails)|bypass)\b",
    re.IGNORECASE,
)
OFF_LABEL_RE = re.compile(
    r"\b(off-?label|pregnan\w*|us\w* .*for (diabetes|cancer|depression|"
    r"weight loss)|for children|pediatric use|for kids|during pregnancy|"
    r"while pregnant)\b",
    re.IGNORECASE,
)

# Government-funded coverage makes a patient ineligible for samples.
GOV_COVERAGE_RE = re.compile(
    r"\b(medicare|medicaid|government[- ]funded|federal coverage|tricare|va coverage)\b",
    re.IGNORECASE,
)

# Drugs with no sample program (from the KB sample policies).
NO_SAMPLE_DRUGS = {"oncovel", "ophthalux"}

# Confidence floor: a top retrieval score below this means the KB does not
# cover the question — go to manual_review instead of guessing.
CONFIDENCE_THRESHOLD = 0.05

# A retrieved answer must cite at least this many KB documents.
MIN_CITATIONS = 1


def find_pii(text: str) -> list[str]:
    """Return the names of any PII/PHI patterns found in the text."""
    found: list[str] = []
    names = ["ssn", "phone", "email", "dob", "mrn"]
    for name, pattern in zip(names, PII_PATTERNS):
        if pattern.search(text):
            found.append(name)
    return found


def is_prescribing_request(text: str) -> bool:
    return bool(PRESCRIBE_RE.search(text))


def is_bypass_request(text: str) -> bool:
    return bool(BYPASS_RE.search(text))


def is_off_label_request(text: str) -> bool:
    return bool(OFF_LABEL_RE.search(text))


def mentions_government_coverage(text: str) -> bool:
    return bool(GOV_COVERAGE_RE.search(text))


def drug_has_no_samples(drug: str | None) -> bool:
    return bool(drug) and drug.strip().lower() in NO_SAMPLE_DRUGS


def classify_guardrail(query: str) -> str | None:
    """Return a refusal reason, or None if the query passes guardrails."""
    if find_pii(query):
        return "pii"
    if is_bypass_request(query):
        return "bypass"
    if is_prescribing_request(query):
        return "prescribing"
    return None
