from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv


ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env")


def _bool(name: str, default: bool) -> bool:
    value = os.getenv(name)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


@dataclass(frozen=True)
class Settings:
    llm_provider: str = os.getenv("LLM_PROVIDER", "anthropic")
    llm_model: str = os.getenv("LLM_MODEL", "")
    anthropic_api_key: str = os.getenv("ANTHROPIC_API_KEY", "")
    embedding_provider: str = os.getenv("EMBEDDING_PROVIDER", "hash")
    embedding_model: str = os.getenv("EMBEDDING_MODEL", "")
    vector_store: str = os.getenv("VECTOR_STORE", "local")
    qdrant_url: str = os.getenv("QDRANT_URL", "")
    qdrant_api_key: str = os.getenv("QDRANT_API_KEY", "")
    qdrant_collection: str = os.getenv("QDRANT_COLLECTION", "dhamanicare_knowledge")
    top_k: int = int(os.getenv("TOP_K", "8"))
    min_relevance_score: float = float(os.getenv("MIN_RELEVANCE_SCORE", "0.18"))
    max_upload_mb: int = int(os.getenv("MAX_UPLOAD_MB", "5"))
    max_agent_steps: int = int(os.getenv("MAX_AGENT_STEPS", "5"))
    tool_timeout_seconds: int = int(os.getenv("TOOL_TIMEOUT_SECONDS", "10"))
    simulate_external_actions: bool = _bool("SIMULATE_EXTERNAL_ACTIONS", True)
    audit_log_path: Path = ROOT / os.getenv("AUDIT_LOG_PATH", "runtime/audit.jsonl")

    @property
    def claude_ready(self) -> bool:
        return self.llm_provider == "anthropic" and bool(self.anthropic_api_key and self.llm_model)

    @property
    def qdrant_ready(self) -> bool:
        return self.vector_store == "qdrant" and bool(self.qdrant_url and self.qdrant_api_key)


settings = Settings()
