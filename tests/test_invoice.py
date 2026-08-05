from datetime import date

from src.schemas import ClaimIntake
from src.tools.invoice import extract_invoice_evidence


def claim(**overrides) -> ClaimIntake:
    values = {
        "invoice_ref": "INV-DEMO-77",
        "invoice_text": "فاتورة INV-DEMO-77 · تاريخ الشراء 2026/02/04 · Northstar Air 14",
        "product_ref": "PRD-LAP-001",
        "purchase_date": date(2026, 2, 4),
        "issue_category": "hardware_failure",
        "issue_description": "الجهاز لا يعمل بعد الشراء.",
        "intent": "check_eligibility",
        "evidence_refs": ["INV-DEMO-77"],
    }
    values.update(overrides)
    return ClaimIntake(**values)


def test_invoice_extraction_uses_supplied_text_without_order_lookup():
    result = extract_invoice_evidence(claim())
    assert result.status == "extracted"
    assert result.purchase_date == date(2026, 2, 4)
    assert result.product_ref == "PRD-LAP-001"
    assert "NO_ORDER_DATABASE_LOOKUP" in result.reason_codes


def test_invoice_conflict_is_visible():
    result = extract_invoice_evidence(claim(invoice_text="فاتورة INV-DEMO-77 · تاريخ 2026-02-05 · Northstar Air 14"))
    assert result.status == "conflict"
    assert "PURCHASE_DATE_CONFLICT" in result.reason_codes
