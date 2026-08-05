from __future__ import annotations

import html
import json
from datetime import date

import streamlit as st

from src.agent.orchestrator import WarrantyAgent
from src.agent.tool_registry import ToolRegistry
from src.config import settings
from src.data import find_faults, list_products, parse_date, read_csv
from src.rag.pipeline import GovernedRAG
from src.schemas import ClaimIntake, FaultAssessment, FinalResponse
from src.tools.faults import classify_fault


st.set_page_config(
    page_title="DhamaniCare | خدمة الضمان",
    page_icon="◈",
    layout="wide",
    initial_sidebar_state="collapsed",
)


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
    "water_cooler": "برادات المياه",
    "cleaning_appliances": "أجهزة التنظيف",
    "ventilation": "التهوية والشفاطات",
    "coffee_appliances": "القهوة والمشروبات",
    "microwave": "الميكروويف",
    "dishwasher": "غسالات الصحون",
    "fan": "المراوح",
    "toaster": "المحمصات",
    "evaporative_cooler": "المبرد الصحراوي",
    "food_processor": "العصارات ومحضرات الطعام",
    "any": "عام",
}

ISSUE_LABELS = {
    "performance_degradation": "الأداء أضعف من المعتاد",
    "power_failure": "لا يعمل أو لا يشتغل",
    "hardware_failure": "عطل في أحد المكونات",
    "leakage": "تسريب أو تجمع ماء",
    "error_code": "ظهور رمز خطأ",
    "accidental_damage": "ضرر بسبب سقوط أو حادث",
    "liquid_damage": "ضرر بسبب السوائل",
    "cosmetic_damage": "ضرر شكلي أو خدوش",
    "safety_incident": "رائحة احتراق أو دخان أو شرر",
    "normal_behavior": "قد يكون سلوكًا طبيعيًا",
}

INTENT_LABELS = {
    "check_eligibility": "أريد معرفة هل يغطي الضمان الحالة",
    "check_and_prepare": "أريد التحقق وتجهيز مسودة طلب",
    "prepare_claim": "أريد تجهيز مسودة طلب فقط",
}

REGION_LABELS = {"ALL": "كل مناطق الخدمة", "RIYADH": "الرياض", "JEDDAH": "جدة", "EAST": "المنطقة الشرقية"}
TOOL_LABELS = {
    "classify_fault_risk": ("فهم وصف المشكلة", "قرأ الوصف وحدد مستوى السلامة والمسار المناسب."),
    "extract_invoice_evidence": ("قراءة إثبات الشراء", "استخرج رقم الفاتورة والتاريخ والمنتج من البيانات التي أدخلتها فقط."),
    "check_warranty_eligibility": ("التحقق من التغطية", "طابق الفئة والتاريخ ونوع المشكلة مع قواعد الضمان."),
    "generate_claim_packet": ("تجهيز مسودة الطلب", "جهز ملفًا داخليًا للمراجعة، بدون إرسال خارجي."),
    "lookup_order_record": ("مطابقة بيانات الطلب", "تحقق من وجود الطلب ضمن السجل التجريبي."),
}
RISK_LABELS = {"low": "منخفض", "medium": "متوسط", "high": "مرتفع", "critical": "حرج"}
SOURCE_LABELS = {
    "common_faults.md": "دليل الحالات",
    "warranty_policy.md": "سياسة الضمان",
    "diagnosis_governance.md": "قواعد الحماية",
    "required_evidence.md": "المستندات المطلوبة",
    "exclusions_policy.md": "الاستثناءات",
    "routing_and_pricing_policy.md": "قنوات الخدمة",
    "service_channels.md": "قنوات الخدمة",
    "service_terms.md": "شروط الخدمة",
    "invoice_evidence_governance.md": "إثبات الشراء",
}
SECTION_LABELS = {"كتالوج الأعطال الشائعة": "دليل الحالات", "حالات طبيعية محتملة": "سلوك محتمل", "فئات الأجهزة": "الفئات المدعومة"}
STATUS_LABELS = {
    "eligible": ("مبدئيًا مشمول", "ابدأ بخطوة الخدمة المقترحة بعد مراجعة البيانات.", "positive"),
    "not_eligible": ("غير مشمول حسب البيانات الحالية", "يمكنك مراجعة الاستثناء أو طلب مراجعة بشرية.", "negative"),
    "needs_evidence": ("نحتاج معلومة إضافية", "لن نصدر قرارًا واثقًا قبل اكتمال الدليل.", "warning"),
    "manual_review": ("يحتاج مراجعة مختص", "الحالة لا تُحسم آليًا، وسيظهر لك المسار الآمن التالي.", "warning"),
    "unsupported": ("الحالة خارج النطاق", "اختر نوع مشكلة مدعومًا أو اطلب مساعدة الفريق.", "warning"),
    "error": ("تعذر إكمال التقييم", "راجع البيانات وأعد المحاولة.", "negative"),
}


def esc(value: object) -> str:
    return html.escape(str(value))


def inject_styles() -> None:
    st.markdown(
        """
        <style>
        @import url('https://fonts.googleapis.com/css2?family=IBM+Plex+Sans+Arabic:wght@400;500;600;700&family=Space+Grotesk:wght@500;600;700&display=swap');
        :root {
          --ink:#142238; --ink-soft:#41516a; --paper:#f6f8f7; --card:#ffffff;
          --line:#dfe7e4; --blue:#2355d9; --blue-dark:#17388f; --mint:#d9f4ec;
          --mint-strong:#2fae8b; --amber:#c98213; --amber-bg:#fff4dc;
          --red:#b33c49; --red-bg:#fff0f1; --muted:#708096;
        }
        .stApp { background:var(--paper); color:var(--ink); font-family:'IBM Plex Sans Arabic', sans-serif; }
        .block-container { max-width:1240px; padding:1.2rem 1.2rem 4.5rem; }
        h1,h2,h3,h4,p,span,label,button,div { font-family:'IBM Plex Sans Arabic', sans-serif; }
        h1,h2,h3 { color:var(--ink); letter-spacing:-.025em; }
        [data-testid="stHeader"] { background:transparent; }
        .masthead { display:flex; align-items:center; justify-content:space-between; gap:1rem; padding:.7rem 0 1.25rem; border-bottom:1px solid var(--line); direction:rtl; }
        .brand-lockup { display:flex; align-items:center; gap:.75rem; }
        .brand-mark { width:43px; height:43px; display:grid; place-items:center; color:#fff; background:var(--blue); border-radius:14px 14px 14px 3px; font-family:'Space Grotesk'; font-size:1.25rem; box-shadow:0 8px 22px #2355d92e; }
        .brand-name { font-family:'Space Grotesk'; font-weight:700; font-size:1.3rem; color:var(--ink); }
        .brand-sub { color:var(--muted); font-size:.73rem; margin-top:-.12rem; }
        .trust-chip { border:1px solid #b8dfd5; background:#effaf6; color:#167a62; border-radius:999px; padding:.43rem .78rem; font-size:.73rem; white-space:nowrap; }
        .hero { display:grid; grid-template-columns:minmax(0,1.25fr) minmax(250px,.75fr); gap:1.2rem; align-items:stretch; margin:1.5rem 0 1.15rem; direction:rtl; }
        .hero-copy { padding:1.7rem 0 .9rem; }
        .eyebrow { display:inline-flex; align-items:center; gap:.4rem; color:var(--blue); font-size:.73rem; font-weight:700; letter-spacing:.06em; margin-bottom:.8rem; }
        .eyebrow:before { content:''; width:25px; height:2px; background:var(--blue); display:inline-block; }
        .hero h1 { margin:0; font-size:clamp(2.25rem,5vw,4.7rem); line-height:1.04; max-width:720px; }
        .hero h1 em { color:var(--blue); font-style:normal; }
        .hero-copy p { max-width:670px; color:var(--ink-soft); font-size:1rem; line-height:1.95; margin:1.1rem 0 0; }
        .service-card { position:relative; overflow:hidden; min-height:210px; background:var(--ink); color:#fff; border-radius:24px; padding:1.35rem; box-shadow:0 14px 34px #14223818; }
        .service-card:after { content:''; position:absolute; width:180px; height:180px; border:1px solid #ffffff25; border-radius:50%; left:-42px; bottom:-75px; box-shadow:0 0 0 18px #ffffff0c,0 0 0 38px #ffffff06; }
        .service-card .kicker { color:#9cebd7; font-size:.7rem; letter-spacing:.09em; font-weight:700; }
        .service-card h2 { color:#fff; margin:.75rem 0 .6rem; font-size:1.55rem; line-height:1.25; }
        .service-card p { color:#c8d5e5; font-size:.84rem; line-height:1.8; max-width:300px; }
        .service-seal { position:absolute; left:1.4rem; top:1.2rem; width:54px; height:54px; border:1px solid #9cebd766; border-radius:50%; display:grid; place-items:center; color:#9cebd7; font-family:'Space Grotesk'; font-size:1.1rem; }
        .section-head { display:flex; align-items:end; justify-content:space-between; gap:1rem; direction:rtl; margin:2.1rem 0 .75rem; }
        .section-head h2 { margin:0; font-size:1.45rem; }
        .section-head p { margin:0; color:var(--muted); font-size:.78rem; }
        .metric-strip { display:grid; grid-template-columns:repeat(3,1fr); gap:.7rem; direction:rtl; margin:.9rem 0 1.3rem; }
        .metric { background:var(--card); border:1px solid var(--line); border-radius:16px; padding:.9rem 1rem; display:flex; align-items:center; gap:.75rem; min-height:70px; }
        .metric-icon { width:31px; height:31px; display:grid; place-items:center; border-radius:10px; background:var(--mint); color:#167a62; font-weight:700; }
        .metric strong { color:var(--ink); font-family:'Space Grotesk'; font-size:1rem; display:block; }
        .metric span { color:var(--muted); font-size:.72rem; display:block; margin-top:.12rem; }
        .card { background:var(--card); border:1px solid var(--line); border-radius:20px; padding:1.2rem; box-shadow:0 7px 18px #14223808; }
        .form-intro { display:flex; justify-content:space-between; align-items:start; gap:1rem; direction:rtl; padding-bottom:1rem; border-bottom:1px solid var(--line); margin-bottom:1rem; }
        .form-intro h3 { margin:0 0 .3rem; font-size:1.15rem; }
        .form-intro p { color:var(--muted); font-size:.78rem; line-height:1.7; margin:0; }
        .step-badge { color:var(--blue); background:#eef2ff; border:1px solid #cbd6ff; border-radius:999px; padding:.4rem .7rem; font-size:.7rem; white-space:nowrap; }
        .helper { color:var(--muted); font-size:.74rem; line-height:1.7; direction:rtl; text-align:right; margin:.4rem 0 0; }
        .notice { background:#f1f6ff; border:1px solid #d7e2ff; color:#3f5270; border-radius:13px; padding:.78rem .9rem; font-size:.78rem; line-height:1.85; direction:rtl; text-align:right; }
        .notice.safe { background:#effaf6; border-color:#c7eadf; color:#1d6d5b; }
        .notice.warn { background:var(--amber-bg); border-color:#f3d79d; color:#805511; }
        .stTextInput input, .stTextArea textarea, div[data-baseweb="input"] > div { background:#fbfcfc !important; color:var(--ink) !important; border-color:#cedbd8 !important; border-radius:11px !important; }
        [data-testid="stSelectbox"] div[data-baseweb="select"] > div, [data-testid="stSelectbox"] [role="combobox"], [data-testid="stSelectbox"] input { background:#ffffff !important; color:var(--ink) !important; border-color:#cedbd8 !important; border-radius:11px !important; }
        [data-testid="stSelectbox"] div[data-baseweb="select"] *, [data-testid="stSelectbox"] [role="combobox"] * { color:var(--ink) !important; fill:var(--ink) !important; }
        div[data-baseweb="popover"], ul[role="listbox"], li[role="option"] { background:#ffffff !important; color:var(--ink) !important; border-color:#dfe7e4 !important; }
        li[role="option"]:hover, li[role="option"][aria-selected="true"] { background:#eef5ff !important; color:var(--blue-dark) !important; }
        input, textarea { direction:rtl; text-align:right; }
        label, [data-testid="stWidgetLabel"] p { color:var(--ink-soft) !important; font-size:.78rem !important; font-weight:600 !important; }
        .stButton > button, .stFormSubmitButton > button, .stDownloadButton > button { border-radius:12px; border:1px solid var(--blue); background:var(--blue); color:#fff; font-weight:700; width:100%; min-height:2.8rem; box-shadow:0 8px 18px #2355d926; }
        .stButton > button:hover, .stFormSubmitButton > button:hover, .stDownloadButton > button:hover { background:var(--blue-dark); border-color:var(--blue-dark); color:#fff; }
        div[data-testid="stForm"] { background:var(--card); border:1px solid var(--line); border-radius:20px; padding:1.2rem; box-shadow:0 7px 18px #14223808; }
        .status-banner { display:flex; align-items:center; gap:.7rem; border-radius:17px; padding:1rem 1.1rem; margin:.7rem 0 1rem; direction:rtl; }
        .status-banner .dot { width:10px; height:10px; border-radius:50%; background:currentColor; box-shadow:0 0 0 5px #ffffffaa; }
        .status-banner h3 { color:inherit; margin:0; font-size:1rem; }
        .status-banner p { color:inherit; opacity:.83; margin:.15rem 0 0; font-size:.76rem; }
        .status-positive { background:var(--mint); color:#167a62; border:1px solid #b5e5d7; }
        .status-negative { background:var(--red-bg); color:var(--red); border:1px solid #f0c4c8; }
        .status-warning { background:var(--amber-bg); color:#8a5c16; border:1px solid #efd69e; }
        .decision-card { background:var(--ink); border-radius:20px; padding:1.35rem; color:#fff; direction:rtl; box-shadow:0 12px 26px #14223818; }
        .decision-card .eyebrow { color:#9cebd7; margin:0; }
        .decision-card h3 { color:#fff; margin:.65rem 0 .55rem; font-size:1.25rem; line-height:1.55; }
        .decision-card p { color:#c9d5e3; font-size:.82rem; line-height:1.9; margin:0; }
        .action-grid { display:grid; grid-template-columns:repeat(2,1fr); gap:.65rem; margin-top:.9rem; direction:rtl; }
        .action-card { background:#f7faf9; border:1px solid var(--line); border-radius:14px; padding:.85rem; min-height:90px; }
        .action-card .label { color:var(--muted); font-size:.7rem; display:block; margin-bottom:.3rem; }
        .action-card strong { color:var(--ink); font-size:.82rem; line-height:1.6; }
        .trace-title { display:flex; justify-content:space-between; align-items:center; direction:rtl; margin:1.2rem 0 .65rem; }
        .trace-title h3 { margin:0; font-size:1rem; }
        .trace-title span { color:var(--muted); font-size:.7rem; }
        .trace { border-right:2px solid #cdd9ff; padding-right:1rem; direction:rtl; }
        .trace-step { position:relative; padding:0 0 1rem; }
        .trace-step:before { content:''; position:absolute; right:-1.42rem; top:.18rem; width:9px; height:9px; border-radius:50%; background:var(--blue); border:3px solid #eef2ff; }
        .trace-step:last-child { padding-bottom:0; }
        .trace-step strong { display:block; color:var(--ink); font-size:.82rem; }
        .trace-step span { display:block; color:var(--muted); font-size:.74rem; line-height:1.7; margin-top:.15rem; }
        .source { background:#fbfdfc; border:1px solid var(--line); border-right:3px solid var(--mint-strong); border-radius:13px; padding:.85rem; margin:.55rem 0; direction:rtl; text-align:right; }
        .source .source-meta { color:#167a62; font-size:.76rem; font-weight:700; }
        .source .source-copy { color:var(--ink-soft); font-size:.75rem; line-height:1.7; margin-top:.25rem; }
        .source .source-score { color:var(--muted); font-size:.68rem; margin-top:.4rem; }
        .tool-row { display:flex; align-items:center; justify-content:space-between; gap:.8rem; padding:.7rem 0; border-bottom:1px solid var(--line); direction:rtl; }
        .tool-row:last-child { border-bottom:0; }
        .tool-row strong { color:var(--ink); font-size:.78rem; }
        .tool-row small { color:var(--muted); display:block; font-size:.69rem; line-height:1.6; }
        .tool-status { color:#167a62; font-size:.7rem; white-space:nowrap; }
        .tool-status.failed { color:var(--red); }
        .fault-card { background:var(--card); border:1px solid var(--line); border-radius:17px; padding:1rem; min-height:185px; box-shadow:0 7px 18px #14223808; direction:rtl; text-align:right; }
        .fault-card h3 { margin:.15rem 0 .55rem; font-size:.96rem; }
        .fault-card p { color:var(--ink-soft); line-height:1.8; font-size:.78rem; margin:.3rem 0; }
        .risk-low { color:#167a62; } .risk-medium { color:#9a6818; } .risk-high,.risk-critical { color:var(--red); }
        .empty-state { text-align:center; background:var(--card); border:1px dashed #bfd0cc; border-radius:18px; padding:2rem 1rem; color:var(--muted); direction:rtl; }
        .rtl { direction:rtl; text-align:right; }
        footer { color:#8a99a9; font-size:.7rem; text-align:center; margin-top:3.5rem; direction:rtl; }
        @media (max-width: 760px) {
          .block-container { padding:1rem .75rem 3rem; }
          .masthead { padding-top:.35rem; } .trust-chip { font-size:.62rem; padding:.35rem .55rem; }
          .hero { grid-template-columns:1fr; gap:.7rem; margin-top:1rem; } .hero-copy { padding:.7rem 0 .2rem; }
          .hero h1 { font-size:2.6rem; } .service-card { min-height:185px; border-radius:19px; }
          .metric-strip { grid-template-columns:1fr; } .metric { min-height:58px; }
          .section-head { margin-top:1.5rem; } .section-head h2 { font-size:1.25rem; }
          .form-intro { flex-direction:column; } .action-grid { grid-template-columns:1fr; }
          .card, div[data-testid="stForm"] { padding:.9rem; border-radius:16px; }
        }
        @media (prefers-reduced-motion: reduce) { * { scroll-behavior:auto !important; transition:none !important; animation:none !important; } }
        </style>
        """,
        unsafe_allow_html=True,
    )


@st.cache_resource
def resources() -> tuple[GovernedRAG, WarrantyAgent]:
    rag = GovernedRAG()
    rag.ingest()
    return rag, WarrantyAgent(ToolRegistry())


def header() -> None:
    st.markdown(
        """
        <div class="masthead">
          <div class="brand-lockup"><div class="brand-mark">ض</div><div><div class="brand-name">DhamaniCare</div><div class="brand-sub">خدمة ضمان أوضح، بخطوة صحيحة</div></div></div>
          <div class="trust-chip">بيانات تجريبية · إجراءات آمنة</div>
        </div>
        <div class="hero">
          <div class="hero-copy"><div class="eyebrow">مركز مساعدة الضمان</div><h1>من وصف العطل إلى<br><em>الخطوة الصحيحة.</em></h1><p>اكتب ما يحدث لجهازك، وسنطابق الحالة مع فئته وشروط الضمان، ثم نوضح لك النتيجة والدليل والمسار المناسب — بدون تخمين أو وعود غير مؤكدة.</p></div>
          <div class="service-card"><div class="service-seal">DC</div><div class="kicker">CARE DESK / 01</div><h2>قرار مفهوم<br>ودليل ظاهر</h2><p>كل نتيجة تمر عبر فحص سلامة، تحقق من البيانات، ومراجعة مصادر معتمدة قبل عرض التوصية.</p></div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def metrics(rag: GovernedRAG) -> None:
    st.markdown(
        f"""<div class="metric-strip"><div class="metric"><div class="metric-icon">✓</div><div><strong>{len(rag.records)}</strong><span>قاعدة حالات وشروط</span></div></div><div class="metric"><div class="metric-icon">⌁</div><div><strong>دليل ظاهر</strong><span>نعرض مصدر النتيجة لك</span></div></div><div class="metric"><div class="metric-icon">◈</div><div><strong>فحص آمن</strong><span>لا إصلاحات خطرة أو إجراءات خارجية</span></div></div></div>""",
        unsafe_allow_html=True,
    )


def section_head(title: str, subtitle: str) -> None:
    st.markdown(f'<div class="section-head"><div><h2>{esc(title)}</h2><p>{esc(subtitle)}</p></div></div>', unsafe_allow_html=True)


def product_options(products: list[dict[str, str]], category: str) -> list[dict[str, str]]:
    filtered = [row for row in products if row.get("category") == category]
    return filtered or products


def render_decision_trace(result: FinalResponse) -> None:
    st.markdown('<div class="trace-title"><h3>كيف وصلنا للنتيجة؟</h3><span>شفافية القرار</span></div>', unsafe_allow_html=True)
    st.markdown('<div class="trace"><div class="trace-step"><strong>قراءة وصف المشكلة</strong><span>تم تحديد نوع الحالة ومستوى السلامة قبل أي قرار.</span></div><div class="trace-step"><strong>قراءة إثبات الشراء</strong><span>تمت قراءة رقم الفاتورة والتاريخ من البيانات المدخلة فقط، بدون بحث في قاعدة فواتير.</span></div><div class="trace-step"><strong>مطابقة الفئة والشروط</strong><span>تمت مقارنة الفئة والتاريخ ونوع المشكلة مع قواعد الضمان.</span></div><div class="trace-step"><strong>مراجعة الدليل</strong><span>القرار لا يعتمد على تشابه النص وحده؛ يظهر فقط عند وجود مصدر كافٍ.</span></div></div>', unsafe_allow_html=True)
    with st.expander("عرض تفاصيل التحقق للمراجعة", expanded=False):
        for tool in result.tools:
            label, description = TOOL_LABELS.get(tool.tool_name, (tool.tool_name, "تنفيذ خطوة تحقق."))
            state = "نجحت" if tool.status == "success" else "لم تكتمل"
            state_class = "" if tool.status == "success" else "failed"
            st.markdown(f'<div class="tool-row"><div><strong>{esc(label)}</strong><small>{esc(description)}</small></div><span class="tool-status {state_class}">{esc(state)} · {tool.duration_ms}ms</span></div>', unsafe_allow_html=True)
        st.markdown(f'<div class="notice safe">معرف المراجعة: <b>{esc(result.audit_id)}</b><br>هذه نسخة تجريبية: لا يتم إنشاء طلب حقيقي أو إرسال رسالة أو تحصيل مبلغ.</div>', unsafe_allow_html=True)


def render_result(result: FinalResponse) -> None:
    status_title, status_hint, status_class = STATUS_LABELS.get(result.status, STATUS_LABELS["error"])
    st.markdown(f'<div class="status-banner status-{status_class}"><span class="dot"></span><div><h3>{esc(status_title)}</h3><p>{esc(status_hint)}</p></div></div>', unsafe_allow_html=True)
    left, right = st.columns([1.25, .75], gap="large")
    with left:
        st.markdown(f'<div class="decision-card"><div class="eyebrow">التوصية الحالية</div><h3>{esc(result.answer)}</h3><p>{esc(result.explanation)}</p></div>', unsafe_allow_html=True)
        action = result.next_steps[0] if result.next_steps else "مراجعة فريق الخدمة"
        evidence = "مكتمل" if result.evidence_state == "sufficient" else "يحتاج استكمالًا"
        invoice_tool = next((tool for tool in result.tools if tool.tool_name == "extract_invoice_evidence" and tool.status == "success"), None)
        invoice_card = ""
        if invoice_tool:
            invoice_ref = invoice_tool.output.get("invoice_ref") or "غير مكتمل"
            invoice_date = invoice_tool.output.get("purchase_date") or "غير مكتمل"
            invoice_card = f'<div class="action-card"><span class="label">بيانات إثبات الشراء</span><strong>{esc(invoice_ref)}<br>{esc(invoice_date)}</strong></div>'
        st.markdown(f'<div class="action-grid"><div class="action-card"><span class="label">الخطوة التالية</span><strong>{esc(action)}</strong></div><div class="action-card"><span class="label">حالة المستندات</span><strong>{esc(evidence)}</strong></div>{invoice_card}</div>', unsafe_allow_html=True)
        if result.missing_evidence:
            st.markdown('<div class="trace-title"><h3>ما الذي ينقص الطلب؟</h3><span>لن نخمن بدلًا عنك</span></div>', unsafe_allow_html=True)
            for item in result.missing_evidence:
                st.markdown(f'<div class="notice warn">◌ {esc(item)}</div>', unsafe_allow_html=True)
        render_decision_trace(result)
        if result.claim_packet:
            payload = result.claim_packet.model_dump(mode="json")
            st.markdown('<div class="trace-title"><h3>مسودة الطلب</h3><span>للمراجعة الداخلية فقط</span></div>', unsafe_allow_html=True)
            st.json(payload)
            st.download_button("تحميل المسودة", json.dumps(payload, ensure_ascii=False, indent=2), file_name=f"{result.claim_packet.claim_ref}.json", mime="application/json")
    with right:
        st.markdown('<div class="card"><div class="trace-title"><h3>مسار الخدمة المقترح</h3><span>ثلاث خطوات واضحة</span></div><div class="trace"><div class="trace-step"><strong>1 · الوصف</strong><span>تم استقبال تفاصيل الحالة.</span></div><div class="trace-step"><strong>2 · التحقق</strong><span>تم فحص السلامة والتغطية والدليل.</span></div><div class="trace-step"><strong>3 · الإجراء</strong><span>يظهر هنا المسار المناسب بدون تنفيذ خارجي.</span></div></div></div>', unsafe_allow_html=True)
        st.markdown('<div class="trace-title"><h3>المصادر التي دعمت النتيجة</h3><span>دليل القرار</span></div>', unsafe_allow_html=True)
        if not result.sources:
            st.markdown('<div class="empty-state">لا يوجد مصدر كافٍ لاتخاذ قرار واثق.<br>أكمل البيانات ثم أعد المحاولة.</div>', unsafe_allow_html=True)
        for source in result.sources:
            strength = "مطابقة قوية" if source.score >= .55 else "مطابقة مساندة"
            source_name = SOURCE_LABELS.get(source.source_name, source.source_name)
            section_name = SECTION_LABELS.get(source.section, source.section)
            st.markdown(f'<div class="source"><div class="source-meta">{esc(source_name)} · {esc(section_name)}</div><div class="source-copy">إصدار السياسة: {esc(source.policy_version)} · صالح من {esc(source.effective_from or "غير محدد")}</div><div class="source-score">{strength} · {source.score:.2f}</div></div>', unsafe_allow_html=True)


def claim_form(rag: GovernedRAG, agent: WarrantyAgent) -> None:
    section_head("ابدأ فحص الضمان", "اختر الفئة أولًا، ثم صف الحالة كما تراها")
    products = list_products()
    available_categories = list(dict.fromkeys(row.get("category", "any") for row in products))
    with st.form("claim_form", clear_on_submit=False):
        st.markdown('<div class="form-intro"><div><h3>بيانات الحالة وإثبات الشراء</h3><p>استخدم رقم الفاتورة وتاريخ الشراء كما يظهران في الإثبات. لا نبحث عن الرقم في قاعدة بيانات طلبات.</p></div><span class="step-badge">01 / 03 · تعريف الحالة</span></div>', unsafe_allow_html=True)
        category_labels = [CATEGORY_LABELS.get(category, category) for category in available_categories]
        category_label = st.selectbox("الفئة", category_labels, index=category_labels.index("أجهزة الكمبيوتر المحمولة") if "أجهزة الكمبيوتر المحمولة" in category_labels else 0)
        category = next((key for key, label in CATEGORY_LABELS.items() if label == category_label), available_categories[0])
        category_products = product_options(products, category)
        product_labels = [f"{row['product_name']} · {row['brand']}" for row in category_products]
        selected_product_label = st.selectbox("المنتج", product_labels)
        selected_product = category_products[product_labels.index(selected_product_label)]
        product_ref = selected_product["product_ref"]
        st.markdown(f'<p class="helper">الفئة المختارة: <b>{esc(category_label)}</b> · اخترنا المنتج من كتالوج الأجهزة، وليس من قاعدة بيانات الفواتير.</p>', unsafe_allow_html=True)
        st.divider()
        intent_label = st.selectbox("ما النتيجة التي تريدها؟", list(INTENT_LABELS.values()))
        issue_label = st.selectbox("ما الذي يحدث؟", list(ISSUE_LABELS.values()))
        issue_category = next((key for key, label in ISSUE_LABELS.items() if label == issue_label), "performance_degradation")
        issue_description = st.text_area("صف المشكلة بجملة أو جملتين", value="الجهاز لا يعمل بعد فترة قصيرة من الشراء.", height=120, help="اذكر ما رأيته فقط: متى بدأ؟ ماذا يحدث؟ هل توجد رائحة أو تسريب؟")
        st.markdown('<p class="helper">مثال جيد: «الثلاجة تعمل لكن لا تبرد، وظهر ماء أسفل الباب منذ أمس».</p>', unsafe_allow_html=True)
        st.divider()
        st.markdown('<div class="form-intro" style="border-bottom:0;margin:0;padding:.15rem 0 .5rem"><div><h3>إثبات الشراء</h3><p>رقم الفاتورة مرجع للإثبات. يمكن للنظام قراءة التاريخ والمنتج من النص الذي تلصقه، إن توفر.</p></div><span class="step-badge">02 / 03 · الإثبات</span></div>', unsafe_allow_html=True)
        col_a, col_b = st.columns(2)
        with col_a:
            invoice_ref = st.text_input("رقم الفاتورة أو إثبات الشراء", value="INV-SIM-1001", help="لا يتم البحث عن الرقم في قاعدة بيانات. يستخدم كمرجع إثبات داخل هذا العرض.")
            purchase_date_text = st.text_input("تاريخ الشراء كما يظهر في الفاتورة", value="2026-02-04", placeholder="YYYY-MM-DD")
        with col_b:
            region_label = st.selectbox("منطقة الخدمة", list(REGION_LABELS.values()))
            region_code = next((key for key, label in REGION_LABELS.items() if label == region_label), "ALL")
            invoice_text = st.text_area("نص ظاهر في الفاتورة (اختياري)", value="فاتورة INV-SIM-1001 · تاريخ الشراء 2026-02-04", height=96, help="ألصق نصًا تجريبيًا فقط. نستخرج منه التاريخ واسم المنتج عند وجودهما.")
        st.markdown('<div class="notice safe">خصوصيتك أولًا: هذه نسخة عرض تعليمية. لا يتم الاتصال بقاعدة بيانات فواتير أو تنفيذ أي إجراء خارجي. استخدم بيانات تجريبية فقط.</div>', unsafe_allow_html=True)
        submitted = st.form_submit_button("تحليل الحالة وإظهار الخطوة التالية")
    if submitted:
        intent = next((key for key, label in INTENT_LABELS.items() if label == intent_label), "check_eligibility")
        purchase_date = parse_date(purchase_date_text)
        missing = []
        if not invoice_ref.strip():
            missing.append("رقم الفاتورة أو إثبات الشراء")
        if not purchase_date:
            missing.append("تاريخ شراء بصيغة YYYY-MM-DD")
        try:
            claim = ClaimIntake(customer_ref="CUST-DEMO", order_ref=invoice_ref.strip(), invoice_ref=invoice_ref.strip(), invoice_text=invoice_text, product_ref=product_ref, purchase_date=purchase_date, issue_category=issue_category, issue_description=issue_description, intent=intent, evidence_refs=[invoice_ref.strip()] if invoice_ref.strip() else [], missing_fields=missing, region_code=region_code, device_name=selected_product["product_name"])
            retrieval = rag.retrieve(f"{category_label} {selected_product['product_name']} {issue_description} {issue_category} warranty coverage invoice purchase evidence safety", region_code=region_code)
            result = agent.run(claim, retrieval)
            st.session_state["result"] = result
        except Exception as exc:
            st.error(f"تعذر التحقق من المدخلات: {type(exc).__name__}")
    if "result" in st.session_state:
        render_result(st.session_state["result"])


def common_faults_page() -> None:
    section_head("دليل الحالات الشائعة", "معلومات أولية تساعدك على وصف المشكلة، وليست تشخيصًا نهائيًا")
    st.markdown('<div class="notice warn">لا تفتح الجهاز ولا تختبر الكهرباء أو الغاز. إذا ظهرت رائحة احتراق أو دخان أو شرر أو تسريب وصل إلى الكهرباء، أوقف الاستخدام واطلب مسار سلامة.</div>', unsafe_allow_html=True)
    rows = find_faults()
    families = sorted({row.get("device_family", "any") for row in rows})
    family_labels = [CATEGORY_LABELS.get(item, item) for item in families]
    selected_label = st.selectbox("تصفح حسب الفئة", ["كل الفئات"] + family_labels)
    selected_family = next((key for key, label in CATEGORY_LABELS.items() if label == selected_label), None)
    shown = [row for row in rows if not selected_family or row.get("device_family") == selected_family or row.get("device_family") == "any"]
    if not shown:
        st.markdown('<div class="empty-state">لا توجد حالات منشورة لهذه الفئة حاليًا.</div>', unsafe_allow_html=True)
    for start in range(0, len(shown), 3):
        columns = st.columns(3)
        for column, row in zip(columns, shown[start : start + 3]):
            risk = RISK_LABELS.get(row.get("safety_level", "medium"), row.get("safety_level", "medium"))
            with column:
                st.markdown(f'<div class="fault-card"><h3>{esc(row.get("symptom", "حالة غير معنونة"))}</h3><p><b>ما قد يفسرها:</b> {esc(row.get("likely_cause", "تحتاج فحصًا"))}</p><p><b>مستوى السلامة:</b> <span class="risk-{esc(row.get("safety_level", "medium"))}">{esc(risk)}</span></p><p><b>المسار المقترح:</b> {esc(row.get("recommended_route", "مراجعة مختص"))}</p></div>', unsafe_allow_html=True)


def quick_diagnosis_page() -> None:
    section_head("فحص سريع وآمن", "اعرف مستوى الاستعجال قبل التفكير في الضمان")
    st.markdown('<div class="notice safe">الفحص هنا يقتصر على فهم مستوى السلامة والمسار. لا يقدم خطوات إصلاح داخلية أو كهربائية أو غازية.</div>', unsafe_allow_html=True)
    products = list_products()
    labels = [f"{row['product_name']} · {CATEGORY_LABELS.get(row['category'], row['category'])}" for row in products]
    selected = st.selectbox("ما الفئة والمنتج؟", labels)
    description = st.text_area("ماذا يحدث الآن؟", value="الجهاز لا يبرد ويوجد ماء تحته.", height=110)
    issue = st.selectbox("ما أقرب وصف للمشكلة؟", list(ISSUE_LABELS.values()))
    issue_key = next((key for key, label in ISSUE_LABELS.items() if label == issue), "performance_degradation")
    if st.button("فحص مستوى السلامة والمسار", use_container_width=True):
        product_ref = products[labels.index(selected)]["product_ref"]
        claim = ClaimIntake(customer_ref="CUST-DEMO", order_ref="ORD-DEMO", product_ref=product_ref, purchase_date=date.today(), issue_category=issue_key, issue_description=description, intent="check_eligibility", device_name=selected)
        result: FaultAssessment = classify_fault(claim)
        risk = RISK_LABELS.get(result.safety_level, result.safety_level)
        style = "warn" if result.safety_level in {"high", "critical"} else "safe"
        st.markdown(f'<div class="decision-card"><div class="eyebrow">نتيجة الفحص الأولي</div><h3>مستوى السلامة: {esc(risk)}</h3><p>{esc(result.likely_cause)}<br><br><b>المسار:</b> {esc(result.recommended_route)}</p></div>', unsafe_allow_html=True)
        for item in result.safe_self_check:
            st.markdown(f'<div class="notice {style}">✓ {esc(item)}</div>', unsafe_allow_html=True)
        if result.stop_use:
            st.error("أوقف الاستخدام ولا تحاول الإصلاح الذاتي. هذه الحالة تحتاج مسار سلامة وفنيًا معتمدًا.")


def policy_page() -> None:
    section_head("الشروط والمواعيد", "نسخة تشغيلية تجريبية للعرض وليست عقدًا قانونيًا نهائيًا")
    st.markdown('<div class="notice warn">المحتوى التالي قواعد تعليمية اصطناعية. تعتمد النسخة التجارية بعد المراجعة القانونية والمالية.</div>', unsafe_allow_html=True)
    tabs = st.tabs(["الضمان", "الاستثناءات", "الخدمة", "الحماية"])
    docs = ["warranty_policy.md", "exclusions_policy.md", "service_terms.md", "diagnosis_governance.md"]
    for tab, document in zip(tabs, docs):
        with tab:
            path = settings.audit_log_path.parent.parent / "data" / "knowledge_base" / document
            if path.exists():
                st.markdown(path.read_text(encoding="utf-8"))
            else:
                st.info("المستند غير متاح")


def evaluation_lab(rag: GovernedRAG, agent: WarrantyAgent) -> None:
    section_head("مركز الجودة", "مساحة عرض داخلية لتجربة حالات النجاح والنقص والفشل الآمن")
    cases = read_csv("claims_seed.csv")
    labels = [f"{case['case_id']} · النتيجة المتوقعة: {case['expected_status']}" for case in cases]
    selected = st.selectbox("اختر حالة اختبار", labels or ["لا توجد حالات"])
    if st.button("تشغيل حالة الجودة", use_container_width=True) and cases:
        case = cases[labels.index(selected)]
        invoice_ref = f"INV-DEMO-{case['case_id']}"
        claim = ClaimIntake(customer_ref="CUST-DEMO", order_ref=invoice_ref, invoice_ref=invoice_ref, invoice_text=f"فاتورة {invoice_ref} · تاريخ الشراء {case['purchase_date']}", product_ref=case["product_ref"], purchase_date=date.fromisoformat(case["purchase_date"]), issue_category=case["issue_category"], issue_description="حالة اختبار تجريبية للجهاز.", intent="check_and_prepare", evidence_refs=[invoice_ref] if case["has_evidence"] == "true" else [], missing_fields=[] if case["has_evidence"] == "true" else ["إثبات الشراء"])
        result = agent.run(claim, rag.retrieve(f"{claim.issue_category} warranty evidence exclusions"))
        expected = case["expected_status"]
        if expected == result.status:
            st.success(f"نجاح الاختبار · expected={expected} · actual={result.status}")
        else:
            st.warning(f"يحتاج مراجعة · expected={expected} · actual={result.status}")
        render_result(result)


def main() -> None:
    inject_styles()
    rag, agent = resources()
    header()
    metrics(rag)
    page = st.radio("التنقل", ["مطالبة جديدة", "فحص سريع", "دليل الحالات", "الشروط والمواعيد", "مركز الجودة"], horizontal=True, label_visibility="collapsed")
    if page == "مطالبة جديدة":
        claim_form(rag, agent)
    elif page == "فحص سريع":
        quick_diagnosis_page()
    elif page == "دليل الحالات":
        common_faults_page()
    elif page == "الشروط والمواعيد":
        policy_page()
    else:
        evaluation_lab(rag, agent)
    st.markdown('<footer>DhamaniCare · خدمة ضمان تعليمية محكومة · جميع الإجراءات الخارجية محاكاة وآمنة</footer>', unsafe_allow_html=True)


if __name__ == "__main__":
    main()
