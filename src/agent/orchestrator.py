from __future__ import annotations

from time import perf_counter
from uuid import uuid4

from src.agent.tool_registry import ToolRegistry
from src.audit import write_audit
from src.config import settings
from src.llm.claude import ClaudeClient
from src.schemas import ClaimIntake, FinalResponse, RetrievalResult, ToolExecution


class WarrantyAgent:
    def __init__(self, registry: ToolRegistry, claude: ClaudeClient | None = None):
        self.registry = registry
        self.claude = claude or ClaudeClient()

    def run(self, claim: ClaimIntake, retrieval: RetrievalResult) -> FinalResponse:
        request_id = f"REQ-SIM-{uuid4().hex[:10].upper()}"
        executions: list[ToolExecution] = []
        eligibility = None
        fault_assessment = None
        invoice_evidence = None
        source_ids = [source.source_id for source in retrieval.sources]
        step_count = 0

        def execute(name: str, callback):
            nonlocal step_count
            if step_count >= settings.max_agent_steps:
                executions.append(ToolExecution(tool_name=name, status="skipped", error_code="STEP_LIMIT"))
                return None
            step_count += 1
            started = perf_counter()
            try:
                output = callback()
                executions.append(ToolExecution(tool_name=name, status="success", output=output.model_dump(mode="json"), duration_ms=int((perf_counter() - started) * 1000)))
                return output
            except Exception as exc:
                executions.append(ToolExecution(tool_name=name, status="failed", error_code=type(exc).__name__, duration_ms=int((perf_counter() - started) * 1000)))
                return None

        # Safety classification is always first. Missing paperwork must never
        # prevent the system from identifying an urgent stop-use situation.
        fault_assessment = execute("classify_fault_risk", lambda: self.registry.fault_classification(claim))

        if fault_assessment is None:
            audit = write_audit(request_id, "warranty_assessment", "manual_review", source_ids, [item.tool_name for item in executions], retrieval.status)
            return FinalResponse(
                request_id=request_id,
                status="manual_review",
                title="تحتاج الحالة مراجعة مختص",
                answer="تعذر التحقق من مستوى السلامة، لذلك لن نصدر قرارًا آليًا.",
                explanation="تم إيقاف المسار الآلي احترازيًا بعد فشل فحص المشكلة.",
                next_steps=["حوّل الحالة لموظف خدمة أو فني معتمد"],
                sources=retrieval.sources,
                tools=executions,
                evidence_state=retrieval.status,
                audit_id=audit.audit_id,
            )

        # This parser works only on the reference/text supplied by the user. It
        # does not query an invoice or order database.
        invoice_evidence = execute("extract_invoice_evidence", lambda: self.registry.invoice_extraction(claim))
        if invoice_evidence is None:
            audit = write_audit(request_id, "warranty_assessment", "manual_review", source_ids, [item.tool_name for item in executions], retrieval.status)
            return FinalResponse(
                request_id=request_id,
                status="manual_review",
                title="تحتاج الحالة مراجعة مختص",
                answer="تعذر قراءة إثبات الشراء، لذلك لن نصدر قرارًا آليًا.",
                explanation="تم إيقاف المسار الآلي احترازيًا بعد فشل استخراج بيانات الإثبات.",
                next_steps=["راجع رقم الفاتورة وتاريخ الشراء"],
                sources=retrieval.sources,
                tools=executions,
                evidence_state=retrieval.status,
                audit_id=audit.audit_id,
            )

        # Retrieval and evidence gates are evaluated after safety and invoice extraction.
        if claim.missing_fields or invoice_evidence.status != "extracted" or retrieval.status in {"empty", "weak", "conflicted"}:
            missing = claim.missing_fields + invoice_evidence.missing_evidence
            if retrieval.status in {"empty", "weak", "conflicted"}:
                missing.append("مصدر سياسة واضح")
            status = "manual_review" if invoice_evidence.status == "conflict" or fault_assessment.stop_use else "needs_evidence"
            title = "تحتاج الحالة مراجعة مختص" if status == "manual_review" else "نحتاج دليلًا إضافيًا"
            answer = "أوقف الاستخدام واطلب فنيًا معتمدًا." if fault_assessment.stop_use else ("توجد بيانات متعارضة في إثبات الشراء." if status == "manual_review" else "لا توجد أدلة كافية لاتخاذ قرار موثوق.")
            explanation = "أكمل الدليل المطلوب ثم أعد المحاولة؛ لن نخمن بدلًا عنك."
            if fault_assessment.stop_use:
                explanation = "توجد إشارة سلامة؛ أوقف الاستخدام أولًا، ثم حوّل الحالة لمسار فني معتمد."
            audit = write_audit(request_id, "warranty_assessment", status, source_ids, [item.tool_name for item in executions], retrieval.status)
            return FinalResponse(
                request_id=request_id,
                status=status,
                title=title,
                answer=answer,
                explanation=explanation,
                missing_evidence=missing,
                next_steps=["أكمل الحقول المطلوبة", "لا يتم إنشاء مطالبة في هذه الحالة"],
                sources=retrieval.sources,
                tools=executions,
                evidence_state=retrieval.status,
                audit_id=audit.audit_id,
            )

        eligibility = execute("check_warranty_eligibility", lambda: self.registry.eligibility(claim, source_ids, invoice_evidence))

        packet = None
        if claim.intent in {"prepare_claim", "check_and_prepare"} and eligibility is not None and not fault_assessment.stop_use:
            packet = execute("generate_claim_packet", lambda: self.registry.claim_packet(claim, eligibility))

        if eligibility is None:
            audit = write_audit(request_id, "warranty_assessment", "error", source_ids, [item.tool_name for item in executions], retrieval.status)
            return FinalResponse(
                request_id=request_id,
                status="error",
                title="تعذر إكمال التقييم",
                answer="تعذر تشغيل أدوات التقييم.",
                explanation="راجع سجل الأدوات وحاول مرة أخرى.",
                sources=retrieval.sources,
                tools=executions,
                evidence_state=retrieval.status,
                audit_id=audit.audit_id,
            )

        final_status = "manual_review" if fault_assessment.stop_use else eligibility.status
        grounded_answer = self.claude.grounded_summary(claim, retrieval, eligibility) or eligibility.explanation
        if fault_assessment.stop_use:
            grounded_answer = "أوقف الاستخدام ولا تحاول الإصلاح الذاتي. " + grounded_answer
        audit = write_audit(request_id, "warranty_assessment", final_status, source_ids, [item.tool_name for item in executions], retrieval.status)
        return FinalResponse(
            request_id=request_id,
            status=final_status,
            title={
                "eligible": "المطالبة تبدو مستحقة",
                "not_eligible": "المطالبة غير مستحقة حسب الأدلة الحالية",
                "needs_evidence": "نحتاج مستندات إضافية",
                "manual_review": "تحتاج الحالة مراجعة بشرية",
                "unsupported": "الحالة غير مدعومة",
            }.get(final_status, "نتيجة التقييم"),
            answer=grounded_answer,
            explanation="القرار مبني على قواعد التحقق ومصادر العرض المعتمدة.",
            missing_evidence=eligibility.missing_evidence,
            next_steps=[eligibility.recommended_route or "مراجعة موظف الدعم"],
            sources=retrieval.sources,
            tools=executions,
            claim_packet=packet,
            evidence_state=retrieval.status,
            audit_id=audit.audit_id,
        )
