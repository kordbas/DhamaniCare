from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass
from datetime import date
from pathlib import Path


@dataclass(frozen=True)
class SourceRecord:
    source_id: str
    source_name: str
    document_version_id: str
    section: str
    policy_version: str
    effective_from: date
    locale: str
    tenant_id: str
    region_code: str
    classification: str
    text: str
    chunk_id: str
    text_hash: str


def _sectionize(text: str) -> list[tuple[str, str]]:
    sections: list[tuple[str, list[str]]] = []
    current = "Document"
    buffer: list[str] = []
    for line in text.splitlines():
        stripped = line.strip()
        if stripped.startswith("#"):
            if buffer:
                sections.append((current, buffer))
                buffer = []
            current = re.sub(r"^#+\s*", "", stripped)
        elif stripped:
            buffer.append(stripped)
    if buffer:
        sections.append((current, buffer))
    return [(heading, " ".join(lines)) for heading, lines in sections]


def load_sources(root: Path) -> list[SourceRecord]:
    records: list[SourceRecord] = []
    for path in sorted(root.glob("*.md")):
        text = path.read_text(encoding="utf-8")
        source_id = f"SRC-{path.stem.upper().replace('_', '-') }"
        version = "2026.08"
        version_id = f"{source_id}:v{version}"
        for index, (section, body) in enumerate(_sectionize(text), start=1):
            normalized = re.sub(r"\s+", " ", body).strip()
            text_hash = hashlib.sha256(normalized.encode("utf-8")).hexdigest()
            records.append(
                SourceRecord(
                    source_id=source_id,
                    source_name=path.name,
                    document_version_id=version_id,
                    section=section,
                    policy_version=version,
                    effective_from=date(2026, 1, 1),
                    locale="ar",
                    tenant_id="DEMO-RETAILER",
                    region_code="ALL",
                    classification="internal_demo",
                    text=normalized,
                    chunk_id=f"{version_id}:section-{index:02d}",
                    text_hash=text_hash,
                )
            )
    return records
