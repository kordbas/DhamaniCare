from __future__ import annotations

from src.schemas import ClaimIntake, ClaimPacket, EligibilityResult, FaultAssessment, InvoiceEvidence
from src.tools.faults import classify_fault
from src.tools.invoice import extract_invoice_evidence
from src.tools.warranty import check_warranty_eligibility, generate_claim_packet


class ToolRegistry:
    def fault_classification(self, claim: ClaimIntake) -> FaultAssessment:
        return classify_fault(claim)

    def invoice_extraction(self, claim: ClaimIntake) -> InvoiceEvidence:
        return extract_invoice_evidence(claim)

    def eligibility(self, claim: ClaimIntake, source_ids: list[str], invoice: InvoiceEvidence) -> EligibilityResult:
        return check_warranty_eligibility(claim, source_ids, invoice)

    def claim_packet(self, claim: ClaimIntake, eligibility: EligibilityResult) -> ClaimPacket:
        if not eligibility.simulated:
            raise ValueError("EXTERNAL_ACTION_DISABLED")
        return generate_claim_packet(claim, eligibility)
