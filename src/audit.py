from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from src.config import settings
from src.schemas import AuditEvent


def write_audit(
    request_id: str,
    action: str,
    status: str,
    source_ids: list[str],
    tool_names: list[str],
    evidence_state: str,
) -> AuditEvent:
    event = AuditEvent(
        audit_id=f"AUD-SIM-{uuid4().hex[:10].upper()}",
        request_id=request_id,
        timestamp=datetime.now(timezone.utc),
        action=action,
        status=status,
        source_ids=source_ids,
        tool_names=tool_names,
        evidence_state=evidence_state,
        simulated=settings.simulate_external_actions,
    )
    path: Path = settings.audit_log_path
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as stream:
        stream.write(json.dumps(event.model_dump(mode="json"), ensure_ascii=False) + "\n")
    return event
