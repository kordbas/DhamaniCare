from datetime import date

from src.agent.orchestrator import WarrantyAgent
from src.agent.tool_registry import ToolRegistry
from src.rag.pipeline import GovernedRAG
from src.schemas import ClaimIntake


def test_fault_risk_and_claim_tools_are_selected_for_combined_intent():
    rag = GovernedRAG()
    rag.ingest()
    claim = ClaimIntake(
        customer_ref="CUST-0001",
        order_ref="ORD-1001",
        invoice_ref="INV-SIM-1001",
        invoice_text="فاتورة INV-SIM-1001 · تاريخ الشراء 2026-01-15 · Northstar Air 14",
        product_ref="PRD-LAP-001",
        purchase_date=date(2026, 1, 15),
        issue_category="hardware_failure",
        issue_description="الجهاز لا يعمل بعد الشراء.",
        intent="check_and_prepare",
        evidence_refs=["INV-SIM-1001"],
    )
    result = WarrantyAgent(ToolRegistry()).run(claim, rag.retrieve("hardware failure warranty evidence"))
    assert [tool.tool_name for tool in result.tools] == ["classify_fault_risk", "extract_invoice_evidence", "check_warranty_eligibility", "generate_claim_packet"]
    assert result.claim_packet is not None
