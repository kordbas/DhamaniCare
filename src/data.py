from __future__ import annotations

import csv
import json
from datetime import date, datetime
from pathlib import Path
from typing import Any

from src.config import ROOT


DATA_ROOT = ROOT / "data"

DEFAULT_RULES: dict[str, Any] = {
    "return_window_days": 14,
    "categories": {
        "laptop": {"warranty_days": 730, "route": "service_center", "covered": ["hardware_failure", "power_failure"]},
        "mobile": {"warranty_days": 365, "route": "service_center", "covered": ["hardware_failure", "power_failure"]},
        "home_appliance": {"warranty_days": 730, "route": "authorized_workshop", "covered": ["hardware_failure", "power_failure"]},
        "small_electronics": {"warranty_days": 365, "route": "service_center", "covered": ["hardware_failure", "power_failure"]},
    },
    "excluded_issues": ["accidental_damage", "liquid_damage", "unauthorized_repair", "cosmetic_damage"],
}


def load_rules() -> dict[str, Any]:
    path = DATA_ROOT / "rules" / "warranty_rules.json"
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    return DEFAULT_RULES


def read_csv(name: str) -> list[dict[str, str]]:
    path = DATA_ROOT / "generated" / name
    if not path.exists():
        return []
    with path.open(newline="", encoding="utf-8") as stream:
        return list(csv.DictReader(stream))


def find_faults(device_family: str | None = None) -> list[dict[str, str]]:
    rows = read_csv("fault_catalog.csv")
    if not device_family:
        return rows
    return [row for row in rows if row.get("device_family") in {device_family, "any"}]


def list_products() -> list[dict[str, str]]:
    return read_csv("products.csv")


def find_product(product_ref: str) -> dict[str, str] | None:
    return next((row for row in read_csv("products.csv") if row["product_ref"] == product_ref), None)


def find_order(order_ref: str) -> dict[str, str] | None:
    return next((row for row in read_csv("orders.csv") if row["order_ref"] == order_ref), None)


def parse_date(value: str) -> date | None:
    if not isinstance(value, str):
        return None
    normalized = value.strip().translate(str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789"))
    for pattern in ("%Y-%m-%d", "%Y/%m/%d", "%d/%m/%Y", "%d-%m-%Y"):
        try:
            return datetime.strptime(normalized, pattern).date()
        except ValueError:
            continue
    return None
