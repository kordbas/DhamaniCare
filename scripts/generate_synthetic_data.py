from __future__ import annotations

import argparse
import csv
import random
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def write_rows(path: Path, rows: list[dict[str, str]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate deterministic DhamaniCare demo records.")
    parser.add_argument("--seed", type=int, default=20260805)
    args = parser.parse_args()
    random.seed(args.seed)
    # Synthetic catalogue only. It deliberately spans the device categories a
    # home-service customer is likely to recognise, not a narrow demo set.
    products = [
        {"product_ref": "PRD-LAP-001", "product_name": "Northstar Air 14", "category": "laptop", "warranty_days": "730", "device_family": "laptop", "brand": "Northstar"},
        {"product_ref": "PRD-LAP-002", "product_name": "Northstar Pro 16", "category": "laptop", "warranty_days": "730", "device_family": "laptop", "brand": "Northstar"},
        {"product_ref": "PRD-LAP-003", "product_name": "Vertex Book 15", "category": "laptop", "warranty_days": "730", "device_family": "laptop", "brand": "Vertex"},
        {"product_ref": "PRD-MOB-001", "product_name": "Orbit One", "category": "mobile", "warranty_days": "365", "device_family": "mobile", "brand": "Orbit"},
        {"product_ref": "PRD-MOB-002", "product_name": "Orbit Max", "category": "mobile", "warranty_days": "365", "device_family": "mobile", "brand": "Orbit"},
        {"product_ref": "PRD-MOB-003", "product_name": "Nova Tab 11", "category": "mobile", "warranty_days": "365", "device_family": "mobile", "brand": "Nova"},
        {"product_ref": "PRD-ELC-001", "product_name": "SignalSound Buds", "category": "small_electronics", "warranty_days": "365", "device_family": "small_electronics", "brand": "SignalSound"},
        {"product_ref": "PRD-ELC-002", "product_name": "GlowDock Mini", "category": "small_electronics", "warranty_days": "365", "device_family": "small_electronics", "brand": "GlowDock"},
        {"product_ref": "PRD-ELC-003", "product_name": "LinkSphere Router", "category": "small_electronics", "warranty_days": "365", "device_family": "small_electronics", "brand": "LinkSphere"},
        {"product_ref": "PRD-HAP-001", "product_name": "HomeCare جهاز منزلي متعدد", "category": "home_appliance", "warranty_days": "730", "device_family": "small_appliances", "brand": "HomeCare"},
        {"product_ref": "PRD-REF-001", "product_name": "PolarHome ثلاجة 500", "category": "refrigeration", "warranty_days": "730", "device_family": "refrigeration", "brand": "PolarHome"},
        {"product_ref": "PRD-REF-002", "product_name": "PolarHome فريزر أفقي", "category": "refrigeration", "warranty_days": "730", "device_family": "refrigeration", "brand": "PolarHome"},
        {"product_ref": "PRD-REF-003", "product_name": "FrostLine ثلاجة بابين", "category": "refrigeration", "warranty_days": "730", "device_family": "refrigeration", "brand": "FrostLine"},
        {"product_ref": "PRD-LAU-001", "product_name": "WashFlow غسالة أمامية", "category": "laundry", "warranty_days": "730", "device_family": "laundry", "brand": "WashFlow"},
        {"product_ref": "PRD-LAU-002", "product_name": "WashFlow مجفف ملابس", "category": "laundry", "warranty_days": "730", "device_family": "laundry", "brand": "WashFlow"},
        {"product_ref": "PRD-LAU-003", "product_name": "SpinMate غسالة علوية", "category": "laundry", "warranty_days": "730", "device_family": "laundry", "brand": "SpinMate"},
        {"product_ref": "PRD-AC-001", "product_name": "CoolNest مكيف سبليت", "category": "air_conditioning", "warranty_days": "730", "device_family": "air_conditioning", "brand": "CoolNest"},
        {"product_ref": "PRD-AC-002", "product_name": "CoolNest مكيف شباك", "category": "air_conditioning", "warranty_days": "730", "device_family": "air_conditioning", "brand": "CoolNest"},
        {"product_ref": "PRD-AC-003", "product_name": "BreezePro مكيف متنقل", "category": "air_conditioning", "warranty_days": "730", "device_family": "air_conditioning", "brand": "BreezePro"},
        {"product_ref": "PRD-COO-001", "product_name": "HeatCraft فرن كهربائي", "category": "cooking_appliances", "warranty_days": "730", "device_family": "cooking_appliances", "brand": "HeatCraft"},
        {"product_ref": "PRD-COO-002", "product_name": "HeatCraft بوتاجاز كهربائي", "category": "cooking_appliances", "warranty_days": "730", "device_family": "cooking_appliances", "brand": "HeatCraft"},
        {"product_ref": "PRD-COO-003", "product_name": "FlameLine سطح طبخ", "category": "cooking_appliances", "warranty_days": "730", "device_family": "cooking_appliances", "brand": "FlameLine"},
        {"product_ref": "PRD-DIS-001", "product_name": "ViewPoint شاشة منزلية", "category": "large_electronics", "warranty_days": "730", "device_family": "large_electronics", "brand": "ViewPoint"},
        {"product_ref": "PRD-DIS-002", "product_name": "ViewPoint شاشة ذكية 65", "category": "large_electronics", "warranty_days": "730", "device_family": "large_electronics", "brand": "ViewPoint"},
        {"product_ref": "PRD-DIS-003", "product_name": "CinemaGlow بروجكتر منزلي", "category": "large_electronics", "warranty_days": "730", "device_family": "large_electronics", "brand": "CinemaGlow"},
        {"product_ref": "PRD-SML-001", "product_name": "BlendMate خلاط", "category": "small_appliances", "warranty_days": "730", "device_family": "small_appliances", "brand": "BlendMate"},
        {"product_ref": "PRD-SML-002", "product_name": "SteamLine مكواة", "category": "small_appliances", "warranty_days": "730", "device_family": "small_appliances", "brand": "SteamLine"},
        {"product_ref": "PRD-SML-003", "product_name": "RiceCraft قدر طبخ", "category": "small_appliances", "warranty_days": "730", "device_family": "small_appliances", "brand": "RiceCraft"},
        {"product_ref": "PRD-SML-004", "product_name": "AirCrisp قلاية هوائية", "category": "small_appliances", "warranty_days": "730", "device_family": "small_appliances", "brand": "AirCrisp"},
        {"product_ref": "PRD-WAT-001", "product_name": "FreshDrop برادة مياه", "category": "water_cooler", "warranty_days": "730", "device_family": "water_cooler", "brand": "FreshDrop"},
        {"product_ref": "PRD-WAT-002", "product_name": "AquaPure موزع ماء", "category": "water_cooler", "warranty_days": "730", "device_family": "water_cooler", "brand": "AquaPure"},
        {"product_ref": "PRD-CLE-001", "product_name": "CleanPath مكنسة", "category": "cleaning_appliances", "warranty_days": "730", "device_family": "cleaning_appliances", "brand": "CleanPath"},
        {"product_ref": "PRD-CLE-002", "product_name": "CleanPath مكنسة روبوت", "category": "cleaning_appliances", "warranty_days": "730", "device_family": "cleaning_appliances", "brand": "CleanPath"},
        {"product_ref": "PRD-VENT-001", "product_name": "AirFlow شفاط مطبخ", "category": "ventilation", "warranty_days": "730", "device_family": "ventilation", "brand": "AirFlow"},
        {"product_ref": "PRD-VENT-002", "product_name": "AirFlow شفاط جداري", "category": "ventilation", "warranty_days": "730", "device_family": "ventilation", "brand": "AirFlow"},
        {"product_ref": "PRD-COF-001", "product_name": "BrewLab ماكينة قهوة", "category": "coffee_appliances", "warranty_days": "730", "device_family": "coffee_appliances", "brand": "BrewLab"},
        {"product_ref": "PRD-COF-002", "product_name": "CalmBrew آلة إسبرسو", "category": "coffee_appliances", "warranty_days": "730", "device_family": "coffee_appliances", "brand": "CalmBrew"},
        {"product_ref": "PRD-MIC-001", "product_name": "HeatWave ميكروويف", "category": "microwave", "warranty_days": "730", "device_family": "microwave", "brand": "HeatWave"},
        {"product_ref": "PRD-DWS-001", "product_name": "ClearWash غسالة صحون", "category": "dishwasher", "warranty_days": "730", "device_family": "dishwasher", "brand": "ClearWash"},
        {"product_ref": "PRD-FAN-001", "product_name": "BreezeCore مروحة", "category": "fan", "warranty_days": "730", "device_family": "fan", "brand": "BreezeCore"},
        {"product_ref": "PRD-FAN-002", "product_name": "BreezeCore مروحة عمودية", "category": "fan", "warranty_days": "730", "device_family": "fan", "brand": "BreezeCore"},
        {"product_ref": "PRD-TOA-001", "product_name": "ToastLine محمصة", "category": "toaster", "warranty_days": "730", "device_family": "toaster", "brand": "ToastLine"},
        {"product_ref": "PRD-EVC-001", "product_name": "CoolMist مبرد صحراوي", "category": "evaporative_cooler", "warranty_days": "730", "device_family": "evaporative_cooler", "brand": "CoolMist"},
        {"product_ref": "PRD-JUI-001", "product_name": "FreshPress عصارة", "category": "food_processor", "warranty_days": "730", "device_family": "food_processor", "brand": "FreshPress"},
        {"product_ref": "PRD-JUI-002", "product_name": "FreshPress محضرة طعام", "category": "food_processor", "warranty_days": "730", "device_family": "food_processor", "brand": "FreshPress"},
    ]
    orders = []
    for index in range(1, 21):
        product = products[(index - 1) % len(products)]
        orders.append({"order_ref": f"ORD-{1000 + index}", "customer_ref": f"CUST-{index:04d}", "product_ref": product["product_ref"], "purchase_date": "2026-01-15", "channel": "online", "evidence_ref": f"INV-SIM-{1000 + index}"})
    write_rows(ROOT / "data/generated/products.csv", products)
    write_rows(ROOT / "data/generated/orders.csv", orders)
    print(f"Generated {len(products)} products and {len(orders)} orders with seed {args.seed}.")


if __name__ == "__main__":
    main()
