"""Generate the synthetic knowledge base for the HCP Engagement Copilot.

All data is fictional: invented drug/brand names, fictional physicians,
fictional payers and policies. No real data, no PII. Deterministic output.
Run: python scripts/generate_data.py
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "docs.json"

DRUGS = [
    ("Cardiorel", "cardiology", "moderate-to-severe hypertension in adults",
     "10 mg once daily, may titrate to 20 mg after 2 weeks",
     "hypersensitivity to the active ingredient; severe hepatic impairment",
     "Store at 20-25 C. Protect from moisture."),
    ("Dermaclear", "dermatology", "moderate plaque psoriasis in adults",
     "One 50 mg tablet once daily with food",
     "active serious infection; known hypersensitivity",
     "Store at 20-25 C. Keep in original container."),
    ("Neurovant", "neurology", "adjunctive treatment of partial-onset seizures in adults",
     "100 mg twice daily, titrated over 4 weeks to a maximum of 400 mg daily",
     "history of severe psychiatric disorder; hypersensitivity",
     "Store below 30 C. Do not freeze."),
    ("Pulmovair", "respiratory", "maintenance treatment of moderate COPD in adults",
     "One inhalation twice daily, morning and evening",
     "hypersensitivity; not for acute bronchospasm rescue",
     "Store at 15-30 C. Keep inhaler dry."),
    ("GlycoBalance", "endocrinology", "type 2 diabetes mellitus in adults as adjunct to diet and exercise",
     "5 mg once daily, may increase to 10 mg after 4 weeks",
     "type 1 diabetes; diabetic ketoacidosis; severe renal impairment",
     "Store at 20-25 C. Protect from light."),
    ("Oncovel", "oncology", "advanced non-small cell lung cancer after prior therapy, in adults",
     "150 mg once daily on an empty stomach",
     "severe hepatic impairment; concomitant strong CYP3A inhibitors",
     "Store at 20-25 C. Keep out of reach of children."),
    ("Rheumexa", "rheumatology", "moderate-to-severe rheumatoid arthritis in adults",
     "20 mg subcutaneous injection once weekly",
     "active tuberculosis; severe infection; hypersensitivity",
     "Refrigerate at 2-8 C. Do not freeze or shake."),
    ("Ophthalux", "ophthalmology", "neovascular age-related macular degeneration in adults",
     "2 mg intravitreal injection every 8 weeks after 3 monthly loading doses",
     "ocular infection; active intraocular inflammation; hypersensitivity",
     "Refrigerate at 2-8 C. Protect from light."),
]

PAYERS = [
    ("Meridian Health Plan", "prior authorization required for all brand specialty drugs; decision within 72 hours for standard requests and 24 hours for urgent requests"),
    ("BeaconCare PPO", "step therapy required: documented failure of two generic alternatives before brand approval"),
    ("SummitCare HMO", "prior authorization required; quantity limits apply; specialty drugs dispensed through network specialty pharmacy only"),
    ("Lakeside Mutual", "coverage verification available by phone or portal; prior authorization decision within 5 business days"),
    ("Pioneer Health Network", "prior authorization required for specialty tier drugs; appeals accepted within 60 days of denial"),
    ("Atlas Federal Employees Plan", "prior authorization required; 30-day supply limit for specialty medications"),
    ("Harborview Medicaid Managed Care", "preferred drug list applies; non-preferred drugs require prior authorization with documented medical necessity"),
    ("Crestline Commercial", "specialty drugs covered under pharmacy benefit; prior authorization decision within 72 hours"),
]

SAMPLE_RULES = [
    ("Cardiorel", "Sample packs of 10 mg are available to licensed prescribers; maximum 2 sample packs per patient per year; samples may not be provided to patients with government-funded coverage."),
    ("Dermaclear", "Starter kits are available through the sample program; one starter kit per patient; prescriber must document the sample in the patient record."),
    ("Neurovant", "Samples are available for titration initiation only; maximum 14-day supply per patient; no samples for patients under 18."),
    ("Pulmovair", "Inhaler samples are available; one device per patient for technique training; samples may not be resold or billed."),
    ("GlycoBalance", "Sample packs available; maximum 30-day supply per patient per year; samples require prescriber attestation of eligibility."),
    ("Oncovel", "No samples available; access is through the patient assistance program and specialty pharmacy only."),
    ("Rheumexa", "Injection training kits are available; samples are limited to one training kit per practice per quarter."),
    ("Ophthalux", "No samples available; administration is in-office by a qualified ophthalmologist only."),
]

MSL_TOPICS = [
    ("Cardiorel", "Medical Science Liaisons can discuss published trial data, real-world evidence, and dosing in special populations on request."),
    ("Dermaclear", "MSLs can share peer-reviewed publications on long-term safety and comparative effectiveness on request."),
    ("Neurovant", "MSLs can discuss titration protocols, drug-interaction data, and seizure-control outcomes from published studies."),
    ("Pulmovair", "MSLs can present inhaler technique training materials and published adherence data to clinical staff."),
    ("GlycoBalance", "MSLs can discuss cardiovascular outcome trial results and renal-function monitoring guidance from the label."),
    ("Oncovel", "MSLs can share biomarker testing guidance and published progression-free survival data on request."),
    ("Rheumexa", "MSLs can discuss immunogenicity data and published long-term safety outcomes."),
    ("Ophthalux", "MSLs can share published visual-acuity outcomes and injection-interval data."),
]


def build_docs():
    docs = []
    n = 0

    def add(category, title, text):
        nonlocal n
        n += 1
        docs.append({"id": f"DOC-{n:03d}", "category": category,
                     "title": title, "text": text})

    for name, area, indication, dosing, contra, storage in DRUGS:
        add("approved_resources",
            f"{name} — Approved Product Summary ({area})",
            f"{name} is indicated for {indication}. Dosing: {dosing}. "
            f"Contraindications: {contra}. {storage} "
            f"This summary is drawn from the approved product labeling for {name}. "
            f"For full prescribing information, refer to the approved labeling.")
        add("safety_info",
            f"{name} — Safety and Monitoring Guidance",
            f"Safety information for {name} ({area}). Contraindications: {contra}. "
            f"Patients should be monitored for hypersensitivity reactions. "
            f"Report adverse events through the approved safety reporting channel. "
            f"Do not use {name} outside its approved indication.")

    for payer, rule in PAYERS:
        add("coverage_access",
            f"Coverage and Access — {payer}",
            f"{payer}: {rule}. "
            f"Coverage verification is available for any prescribed product. "
            f"If a request is denied, an appeal may be submitted with supporting "
            f"clinical documentation. Contact the payer directly for benefit details.")

    for name, rule in SAMPLE_RULES:
        add("sample_policies",
            f"Sample Program Policy — {name}",
            f"{rule} All samples are provided under the Prescription Drug Marketing Act "
            f"(PDMA) and company sample policy. Samples are for prescriber use in "
            f"patient care only and must be documented. Sample requests are reviewed "
            f"by the compliance team before fulfillment.")

    for name, topic in MSL_TOPICS:
        add("msl_support",
            f"Medical Science Liaison Support — {name}",
            f"{topic} MSL engagements are scientific exchanges, not promotional visits. "
            f"To request an MSL engagement, submit a support request with the topic and "
            f"preferred timing. MSLs do not provide prescribing recommendations for "
            f"individual patients.")

    # Enrollment / patient-support procedures (8 docs)
    enroll = [
        ("Enrollment — Patient Support Program",
         "The patient support program assists with enrollment, benefits verification, and "
         "copay support for eligible patients. Enrollment requires prescriber attestation "
         "and patient consent. Support requests are reviewed within 2 business days."),
        ("Enrollment — Copay Assistance Eligibility",
         "Copay assistance is available for commercially insured patients who meet program "
         "criteria. Patients with government-funded coverage are not eligible for copay "
         "assistance. Eligibility is verified during enrollment."),
        ("Enrollment — Prior Authorization Support",
         "The support team prepares prior authorization documentation from the prescriber's "
         "clinical notes and submits it to the payer. Turnaround depends on the payer; "
         "standard requests are tracked until a decision is received."),
        ("Enrollment — Appeals Support",
         "If a prior authorization is denied, the support team can help prepare an appeal "
         "with additional clinical documentation. Appeals must be filed within the payer's "
         "stated window, typically 60 days from denial."),
        ("Enrollment — Specialty Pharmacy Coordination",
         "Specialty medications are dispensed through network specialty pharmacies. The "
         "support team coordinates shipment, storage requirements, and delivery confirmation "
         "with the pharmacy and the prescriber's office."),
        ("Enrollment — Patient Assistance Program",
         "Uninsured or underinsured patients may qualify for the patient assistance program. "
         "Eligibility is based on income and insurance status. Applications are reviewed "
         "within 5 business days of receipt of complete documentation."),
        ("Enrollment — Benefits Verification",
         "Benefits verification confirms the patient's pharmacy benefit, prior authorization "
         "requirements, and estimated out-of-pocket cost before treatment begins. Results "
         "are shared with the prescriber's office within 2 business days."),
        ("Enrollment — Nurse Educator Visit",
         "A nurse educator visit can be requested for injection training or inhaler technique "
         "training. Visits are scheduled by the support team and are educational only; they "
         "do not replace clinical care."),
    ]
    for title, text in enroll:
        add("enrollment_support", title, text)

    return docs


def main():
    docs = build_docs()
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(docs, indent=2))
    cats = {}
    for d in docs:
        cats[d["category"]] = cats.get(d["category"], 0) + 1
    print(f"Wrote {len(docs)} docs to {OUT}: {cats}")


if __name__ == "__main__":
    main()
