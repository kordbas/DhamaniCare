from __future__ import annotations

from datetime import date, datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class ClaimIntake(BaseModel):
    model_config = ConfigDict(extra="forbid")

    customer_ref: str = Field(default="CUST-DEMO", min_length=3, max_length=40)
    # order_ref is retained only for backwards-compatible demo fixtures. The
    # customer flow uses invoice_ref and never looks it up in an order database.
    order_ref: str = Field(default="", max_length=40)
    invoice_ref: str = Field(default="", max_length=80)
    invoice_text: str = Field(default="", max_length=4000)
    product_ref: str = Field(min_length=3, max_length=40)
    purchase_date: date | None = None
    issue_category: str = Field(min_length=2, max_length=60)
    issue_description: str = Field(min_length=8, max_length=2000)
    intent: Literal["check_eligibility", "prepare_claim", "check_and_prepare"]
    evidence_refs: list[str] = Field(default_factory=list, max_length=20)
    missing_fields: list[str] = Field(default_factory=list, max_length=20)
    region_code: str = Field(default="ALL", min_length=2, max_length=20)
    device_name: str | None = Field(default=None, max_length=120)


class FaultAssessment(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: Literal["matched", "unknown", "unsafe"]
    fault_id: str | None = None
    device_family: str | None = None
    symptom: str
    likely_cause: str
    safe_self_check: list[str] = Field(default_factory=list)
    safety_level: Literal["low", "medium", "high", "critical"]
    requires_technician: bool = True
    recommended_route: str
    stop_use: bool = False
    reason_codes: list[str] = Field(default_factory=list)


class SourceRef(BaseModel):
    model_config = ConfigDict(extra="forbid")

    source_id: str
    source_name: str
    document_version_id: str
    section: str
    chunk_id: str
    score: float = Field(ge=0, le=1)
    policy_version: str
    effective_from: date | None = None


class RetrievedChunk(BaseModel):
    model_config = ConfigDict(extra="forbid")

    chunk_id: str
    source_id: str
    source_name: str
    document_version_id: str
    section: str
    text: str
    score: float = Field(ge=0, le=1)
    policy_version: str
    effective_from: date | None = None
    locale: str = "ar"
    tenant_id: str = "DEMO-RETAILER"
    region_code: str = "ALL"


class RetrievalResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: Literal["sufficient", "weak", "empty", "conflicted"]
    chunks: list[RetrievedChunk] = Field(default_factory=list)
    top_score: float = 0
    sources: list[SourceRef] = Field(default_factory=list)
    missing_topics: list[str] = Field(default_factory=list)
    retrieval_run_id: str
    config_hash: str


class EligibilityResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: Literal["eligible", "not_eligible", "needs_evidence", "manual_review", "unsupported"]
    reason_codes: list[str] = Field(default_factory=list)
    explanation: str
    missing_evidence: list[str] = Field(default_factory=list)
    recommended_route: str | None = None
    safety_level: Literal["low", "medium", "high", "critical"] = "low"
    stop_use: bool = False
    source_ids: list[str] = Field(default_factory=list)
    simulated: bool = True


class InvoiceEvidence(BaseModel):
    """Structured, local extraction result from a supplied invoice reference/text."""

    model_config = ConfigDict(extra="forbid")

    status: Literal["extracted", "needs_evidence", "conflict"]
    invoice_ref: str = ""
    purchase_date: date | None = None
    product_ref: str | None = None
    product_name: str | None = None
    category: str | None = None
    extraction_basis: list[str] = Field(default_factory=list)
    missing_evidence: list[str] = Field(default_factory=list)
    reason_codes: list[str] = Field(default_factory=list)


class ClaimPacket(BaseModel):
    model_config = ConfigDict(extra="forbid")

    claim_ref: str
    status: Literal["draft"] = "draft"
    customer_ref: str
    order_ref: str
    invoice_ref: str = ""
    product_ref: str
    issue_summary: str
    eligibility_status: str
    missing_evidence: list[str] = Field(default_factory=list)
    next_step: str
    source_ids: list[str] = Field(default_factory=list)
    simulated: bool = True


class ToolExecution(BaseModel):
    model_config = ConfigDict(extra="forbid")

    tool_name: str
    status: Literal["success", "failed", "skipped"]
    output: dict[str, Any] = Field(default_factory=dict)
    error_code: str | None = None
    duration_ms: int = 0


class FinalResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    request_id: str
    status: Literal["eligible", "not_eligible", "needs_evidence", "manual_review", "unsupported", "error"]
    title: str
    answer: str
    explanation: str
    missing_evidence: list[str] = Field(default_factory=list)
    next_steps: list[str] = Field(default_factory=list)
    sources: list[SourceRef] = Field(default_factory=list)
    tools: list[ToolExecution] = Field(default_factory=list)
    claim_packet: ClaimPacket | None = None
    evidence_state: Literal["sufficient", "weak", "empty", "conflicted"]
    simulated: bool = True
    audit_id: str


class AuditEvent(BaseModel):
    model_config = ConfigDict(extra="forbid")

    audit_id: str
    request_id: str
    timestamp: datetime
    action: str
    status: str
    source_ids: list[str] = Field(default_factory=list)
    tool_names: list[str] = Field(default_factory=list)
    evidence_state: str = "unknown"
    simulated: bool = True
