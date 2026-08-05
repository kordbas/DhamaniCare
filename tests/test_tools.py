from datetime import date

from src.schemas import ClaimIntake
from src.tools.warranty import check_warranty_eligibility, generate_claim_packet


def claim(issue: str = "hardware_failure", evidence: bool = True) -> ClaimIntake:
    return ClaimIntake(
        customer_ref="CUST-0001",
        order_ref="ORD-1001",
        invoice_ref="INV-SIM-1001",
        invoice_text="فاتورة INV-SIM-1001 · تاريخ الشراء 2026-01-15 · Northstar Air 14",
        product_ref="PRD-LAP-001",
        purchase_date=date(2026, 1, 15),
        issue_category=issue,
        issue_description="الجهاز لا يعمل.",
        intent="check_and_prepare",
        evidence_refs=["INV-SIM-1001"] if evidence else [],
        missing_fields=[] if evidence else ["إثبات الشراء"],
    )


def test_eligible_claim():
    result = check_warranty_eligibility(claim(), ["SRC-WARRANTY-POLICY"])
    assert result.status == "eligible"


def test_missing_evidence_is_fail_closed():
    result = check_warranty_eligibility(claim(evidence=False), ["SRC-REQUIRED-EVIDENCE"])
    assert result.status == "needs_evidence"
    assert result.missing_evidence


def test_excluded_issue_is_not_eligible():
    result = check_warranty_eligibility(claim(issue="accidental_damage"), ["SRC-EXCLUSIONS-POLICY"])
    assert result.status == "not_eligible"


def test_claim_packet_is_simulated():
    eligibility = check_warranty_eligibility(claim(), ["SRC-WARRANTY-POLICY"])
    packet = generate_claim_packet(claim(), eligibility)
    assert packet.simulated is True
    assert packet.status == "draft"
