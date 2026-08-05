from __future__ import annotations

import re
from datetime import date

from src.data import find_product, list_products
from src.schemas import ClaimIntake, InvoiceEvidence


_ARABIC_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")
_DATE_PATTERNS = (
    re.compile(r"\b(20\d{2})[-/](0?[1-9]|1[0-2])[-/](0?[1-9]|[12]\d|3[01])\b"),
    re.compile(r"\b(0?[1-9]|[12]\d|3[01])[-/](0?[1-9]|1[0-2])[-/](20\d{2})\b"),
)


def _normalize(value: str) -> str:
    value = value.lower().translate(_ARABIC_DIGITS)
    value = value.replace("أ", "ا").replace("إ", "ا").replace("آ", "ا").replace("ى", "ي").replace("ة", "ه")
    return re.sub(r"\s+", " ", value).strip()


def _extract_date(invoice_text: str) -> date | None:
    normalized = invoice_text.translate(_ARABIC_DIGITS)
    first = _DATE_PATTERNS[0].search(normalized)
    if first:
        year, month, day = map(int, first.groups())
        try:
            return date(year, month, day)
        except ValueError:
            return None
    second = _DATE_PATTERNS[1].search(normalized)
    if second:
        day, month, year = map(int, second.groups())
        try:
            return date(year, month, day)
        except ValueError:
            return None
    return None


def _detect_product(invoice_text: str) -> dict[str, str] | None:
    if not invoice_text.strip():
        return None
    haystack = _normalize(invoice_text)
    candidates = []
    for product in list_products():
        product_name = _normalize(product.get("product_name", ""))
        brand = _normalize(product.get("brand", ""))
        if product_name and product_name in haystack:
            candidates.append(product)
        elif brand and brand in haystack:
            candidates.append(product)
    return candidates[0] if candidates else None


def extract_invoice_evidence(claim: ClaimIntake) -> InvoiceEvidence:
    """Extract only from user-supplied evidence; this function never queries orders.

    A reference number proves that the user has an invoice in this demo. Optional
    pasted invoice text can supply a date or product hint. Conflicts are surfaced
    instead of silently preferring one field.
    """
    invoice_ref = claim.invoice_ref.strip() or claim.order_ref.strip()
    selected_product = find_product(claim.product_ref)
    invoice_date = _extract_date(claim.invoice_text)
    detected_product = _detect_product(claim.invoice_text)
    purchase_date = invoice_date or claim.purchase_date
    basis: list[str] = []
    missing: list[str] = []
    reasons: list[str] = ["NO_ORDER_DATABASE_LOOKUP"]

    if invoice_ref:
        basis.append("رقم الفاتورة المدخل")
    else:
        missing.append("رقم الفاتورة أو إثبات الشراء")
        reasons.append("MISSING_INVOICE_REFERENCE")

    if invoice_date:
        basis.append("تاريخ مستخرج من نص الفاتورة")
    elif claim.purchase_date:
        basis.append("تاريخ شراء مدخل")
    else:
        missing.append("تاريخ الشراء")
        reasons.append("MISSING_PURCHASE_DATE")

    if selected_product:
        basis.append("المنتج المختار من الكتالوج")
    else:
        missing.append("نوع الجهاز")
        reasons.append("UNKNOWN_PRODUCT")

    conflicts: list[str] = []
    if invoice_date and claim.purchase_date and invoice_date != claim.purchase_date:
        conflicts.append("تاريخ الفاتورة يختلف عن تاريخ الشراء المدخل")
        reasons.append("PURCHASE_DATE_CONFLICT")
    if detected_product and selected_product and detected_product["product_ref"] != selected_product["product_ref"]:
        conflicts.append("اسم الجهاز في نص الفاتورة يختلف عن المنتج المختار")
        reasons.append("PRODUCT_CONFLICT")

    if conflicts:
        return InvoiceEvidence(
            status="conflict",
            invoice_ref=invoice_ref,
            purchase_date=purchase_date,
            product_ref=selected_product["product_ref"] if selected_product else None,
            product_name=selected_product["product_name"] if selected_product else None,
            category=selected_product["category"] if selected_product else None,
            extraction_basis=basis,
            missing_evidence=conflicts,
            reason_codes=reasons,
        )
    if missing:
        return InvoiceEvidence(
            status="needs_evidence",
            invoice_ref=invoice_ref,
            purchase_date=purchase_date,
            product_ref=selected_product["product_ref"] if selected_product else None,
            product_name=selected_product["product_name"] if selected_product else None,
            category=selected_product["category"] if selected_product else None,
            extraction_basis=basis,
            missing_evidence=missing,
            reason_codes=reasons,
        )
    return InvoiceEvidence(
        status="extracted",
        invoice_ref=invoice_ref,
        purchase_date=purchase_date,
        product_ref=selected_product["product_ref"],
        product_name=selected_product["product_name"],
        category=selected_product["category"],
        extraction_basis=basis,
        reason_codes=reasons,
    )
