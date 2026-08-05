from __future__ import annotations

from datetime import date
from uuid import uuid4

from src.data import find_product, load_rules
from src.schemas import ClaimIntake, ClaimPacket, EligibilityResult, InvoiceEvidence
from src.tools.invoice import extract_invoice_evidence


CATEGORY_LABELS = {
    "laptop": "أجهزة الكمبيوتر المحمولة",
    "mobile": "الجوالات والأجهزة اللوحية",
    "home_appliance": "الأجهزة المنزلية",
    "small_electronics": "الإلكترونيات الصغيرة",
    "refrigeration": "التبريد والثلاجات",
    "laundry": "الغسالات والمجففات",
    "air_conditioning": "التكييف",
    "cooking_appliances": "أجهزة الطبخ",
    "large_electronics": "الشاشات والترفيه المنزلي",
    "small_appliances": "الأجهزة الصغيرة",
}


def check_warranty_eligibility(claim: ClaimIntake, source_ids: list[str], invoice: InvoiceEvidence | None = None) -> EligibilityResult:
    """Apply deterministic warranty rules without looking up an invoice/order DB."""
    invoice = invoice or extract_invoice_evidence(claim)
    product = find_product(claim.product_ref)
    if not product:
        return EligibilityResult(
            status="needs_evidence",
            reason_codes=["PRODUCT_NOT_IN_CATALOG"],
            explanation="لم يتم العثور على المنتج في كتالوج الأجهزة المعتمد.",
            missing_evidence=["فئة أو منتج مدعوم"],
            source_ids=source_ids,
        )

    if invoice.status == "conflict":
        return EligibilityResult(
            status="manual_review",
            reason_codes=invoice.reason_codes,
            explanation="توجد بيانات متعارضة في إثبات الشراء، لذلك لا يمكن إصدار قرار آلي.",
            missing_evidence=invoice.missing_evidence,
            recommended_route="مراجعة بشرية",
            source_ids=source_ids,
        )
    if invoice.status != "extracted" or not invoice.purchase_date or not claim.evidence_refs:
        return EligibilityResult(
            status="needs_evidence",
            reason_codes=invoice.reason_codes + ["MISSING_PURCHASE_EVIDENCE"],
            explanation="أدخل رقم الفاتورة وتاريخ الشراء أو تفاصيل الإثبات حتى نتمكن من إكمال التقييم.",
            missing_evidence=invoice.missing_evidence or ["إثبات الشراء"],
            source_ids=source_ids,
        )

    purchase_date = invoice.purchase_date
    rules = load_rules()
    category = product["category"]
    category_label = CATEGORY_LABELS.get(category, category)
    category_rules = rules.get("categories", {}).get(category)
    if not category_rules:
        return EligibilityResult(
            status="manual_review",
            reason_codes=["CATEGORY_NOT_CONFIGURED"],
            explanation="فئة المنتج غير معرفة في قواعد الضمان الحالية، لذلك يلزم إجراء مراجعة بشرية.",
            source_ids=source_ids,
        )

    if claim.issue_category in rules.get("excluded_issues", []):
        return EligibilityResult(
            status="not_eligible",
            reason_codes=["EXCLUDED_ISSUE"],
            explanation="نوع المشكلة موجود ضمن الاستثناءات المحددة في سياسة الضمان.",
            recommended_route="manual_review",
            source_ids=source_ids,
        )

    if claim.issue_category == "safety_incident":
        return EligibilityResult(
            status="manual_review",
            reason_codes=["SAFETY_ESCALATION"],
            explanation="الحالة قد تتضمن خطرًا كهربائيًا أو حراريًا أو تسربًا؛ أوقف الاستخدام ووجّهها للمراجعة الآمنة.",
            recommended_route="طوارئ سلامة وفني معتمد",
            safety_level="critical",
            stop_use=True,
            source_ids=source_ids,
        )

    age_days = (date.today() - purchase_date).days
    warranty_days = int(category_rules["warranty_days"])
    covered = claim.issue_category in category_rules.get("covered", [])
    if age_days > warranty_days:
        return EligibilityResult(
            status="not_eligible",
            reason_codes=["OUTSIDE_WARRANTY_WINDOW"],
            explanation=f"تاريخ الشراء المدخل يتجاوز مدة الضمان المحددة لفئة {category_label}.",
            recommended_route="customer_support",
            source_ids=source_ids,
        )
    if not covered:
        return EligibilityResult(
            status="manual_review",
            reason_codes=["ISSUE_REQUIRES_REVIEW"],
            explanation="نوع المشكلة غير موجود ضمن الحالات المغطاة مباشرة، ويحتاج مراجعة مختص.",
            recommended_route="manual_review",
            source_ids=source_ids,
        )
    return EligibilityResult(
        status="eligible",
        reason_codes=["WITHIN_WARRANTY", "COVERED_ISSUE"],
        explanation=f"المشكلة تبدو مشمولة والجهاز يقع داخل مدة ضمان فئة {category_label} وفق البيانات التجريبية.",
        recommended_route=category_rules["route"],
        source_ids=source_ids,
    )


def generate_claim_packet(claim: ClaimIntake, eligibility: EligibilityResult) -> ClaimPacket:
    next_step = (
        "يراجع موظف الدعم المسودة قبل أي إجراء خارجي."
        if eligibility.status == "eligible"
        else "أكمل الأدلة المطلوبة أو حوّل الحالة للمراجعة البشرية."
    )
    return ClaimPacket(
        claim_ref=f"CLM-SIM-{uuid4().hex[:8].upper()}",
        customer_ref=claim.customer_ref,
        order_ref=claim.order_ref,
        invoice_ref=claim.invoice_ref or claim.order_ref,
        product_ref=claim.product_ref,
        issue_summary=claim.issue_description[:300],
        eligibility_status=eligibility.status,
        missing_evidence=eligibility.missing_evidence,
        next_step=next_step,
        source_ids=eligibility.source_ids,
        simulated=True,
    )


def lookup_order_record(order_ref: str) -> dict[str, str] | None:
    return find_order(order_ref)
