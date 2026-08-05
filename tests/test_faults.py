from datetime import date

from src.schemas import ClaimIntake
from src.tools.faults import classify_fault


def test_gas_symptom_is_critical_and_stops_use():
    claim = ClaimIntake(
        customer_ref="CUST-0001",
        order_ref="ORD-1001",
        product_ref="PRD-COO-002",
        purchase_date=date(2026, 1, 15),
        issue_category="safety_incident",
        issue_description="توجد رائحة غاز من البوتاجاز",
        intent="check_eligibility",
    )
    result = classify_fault(claim)
    assert result.safety_level == "critical"
    assert result.stop_use is True
    assert result.requires_technician is True


def test_unknown_fault_fails_safe():
    claim = ClaimIntake(
        customer_ref="CUST-0001",
        order_ref="ORD-1001",
        product_ref="PRD-LAP-001",
        purchase_date=date(2026, 1, 15),
        issue_category="hardware_failure",
        issue_description="هناك أمر غير موصوف في الكتالوج",
        intent="check_eligibility",
    )
    result = classify_fault(claim)
    assert result.status == "unknown"
    assert result.requires_technician is True
