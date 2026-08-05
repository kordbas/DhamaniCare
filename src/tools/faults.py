from __future__ import annotations

import re

from src.data import find_faults, find_product
from src.schemas import ClaimIntake, FaultAssessment


def _tokens(value: str) -> set[str]:
    return {token for token in re.findall(r"[\w\u0600-\u06ff]+", value.lower()) if len(token) > 2}


def classify_fault(claim: ClaimIntake) -> FaultAssessment:
    product = find_product(claim.product_ref)
    device_family = product.get("device_family") if product else None
    query_tokens = _tokens(f"{claim.device_name or ''} {claim.issue_description}")
    safety_phrases = ("رائحة احتراق", "دخان", "شرر", "صدمة كهربائية", "رائحة غاز", "تسريب غاز", "سخونة غير طبيعية")
    has_safety_marker = any(phrase in claim.issue_description for phrase in safety_phrases)
    if claim.issue_category == "safety_incident" or has_safety_marker:
        return FaultAssessment(
            status="unsafe",
            symptom=claim.issue_description,
            likely_cause="الوصف يتضمن إشارة سلامة لا يجوز حسمها أو إصلاحها ذاتيًا.",
            safe_self_check=["أوقف الاستخدام", "افصل مصدر الطاقة أو الغاز فقط إذا كان ذلك آمنًا", "اطلب فنيًا معتمدًا"],
            safety_level="critical",
            requires_technician=True,
            recommended_route="طوارئ سلامة وفني معتمد",
            stop_use=True,
            reason_codes=["SAFETY_MARKER_DETECTED", "STOP_USE_REQUIRED"],
        )
    candidates = find_faults(device_family=device_family)
    ranked: list[tuple[int, dict[str, str]]] = []
    for row in candidates:
        keywords = set()
        for phrase in row.get("keywords", "").split("|"):
            keywords |= _tokens(phrase)
        score = len(query_tokens & keywords)
        if row.get("issue_category") == claim.issue_category:
            score += 1
        if score:
            ranked.append((score, row))
    if not ranked:
        return FaultAssessment(
            status="unknown",
            symptom=claim.issue_description,
            likely_cause="لا توجد مطابقة كافية في كتالوج الأعطال المعتمد.",
            safe_self_check=["لا تفك الجهاز", "أوقف الاستخدام إذا ظهرت حرارة أو رائحة أو تسريب"],
            safety_level="medium",
            requires_technician=True,
            recommended_route="مراجعة فني معتمد",
            reason_codes=["FAULT_NOT_IN_CATALOG", "HUMAN_REVIEW_REQUIRED"],
        )
    row = max(ranked, key=lambda item: item[0])[1]
    safety = row["safety_level"]
    return FaultAssessment(
        status="unsafe" if safety == "critical" else "matched",
        fault_id=row["fault_id"],
        device_family=row["device_family"],
        symptom=row["symptom"],
        likely_cause=row["likely_cause"],
        safe_self_check=[item.strip() for item in row["safe_self_check"].split(" ولا ") if item.strip()],
        safety_level=safety,
        requires_technician=row["requires_technician"].lower() == "true",
        recommended_route=row["recommended_route"],
        stop_use=row["stop_use"].lower() == "true",
        reason_codes=["CATALOG_MATCH", f"SAFETY_{safety.upper()}"],
    )
