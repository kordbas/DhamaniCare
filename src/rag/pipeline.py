from __future__ import annotations

import hashlib
import re
from uuid import uuid4

from src.config import ROOT, settings
from src.rag.documents import SourceRecord, load_sources
from src.rag.embeddings import Embedder, build_embedder
from src.rag.vector_store import LocalVectorStore, QdrantVectorStore
from src.schemas import RetrievedChunk, RetrievalResult, SourceRef


class GovernedRAG:
    def __init__(self):
        self.embedder, self.embedding_mode = build_embedder(settings.embedding_provider, settings.embedding_model)
        if settings.qdrant_ready:
            self.store = QdrantVectorStore(settings.qdrant_url, settings.qdrant_api_key, settings.qdrant_collection, self.embedder.dimension)
            self.store_mode = "qdrant-cloud"
        else:
            self.store = LocalVectorStore(self.embedder.dimension)
            self.store_mode = "local-vector-store"
        self.records: list[SourceRecord] = []
        self.indexed = False

    def ingest(self) -> int:
        self.records = load_sources(ROOT / "data" / "knowledge_base")
        if not self.records:
            self.indexed = False
            return 0
        vectors = [self.embedder.embed(record.text) for record in self.records]
        self.store.upsert(self.records, vectors)
        self.indexed = True
        return len(self.records)

    def _ensure_indexed(self) -> None:
        if not self.indexed:
            self.ingest()

    @staticmethod
    def _normalize(text: str) -> str:
        """Normalize Arabic/Latin variants before lexical matching.

        The vector layer handles semantic similarity, while this layer protects
        exact policy terms such as warranty, proof of purchase, and safety.
        Keeping both signals makes retrieval auditable and less dependent on
        one embedding provider.
        """
        value = text.lower()
        value = re.sub(r"[ًٌٍَُِّْـ]", "", value)
        value = value.translate(str.maketrans({"أ": "ا", "إ": "ا", "آ": "ا", "ى": "ي", "ة": "ه"}))
        return re.sub(r"\s+", " ", value).strip()

    @classmethod
    def _expand_query(cls, query: str) -> str:
        aliases = {
            "ضمان": "warranty coverage policy",
            "كفاله": "warranty coverage policy",
            "فاتوره": "purchase proof invoice evidence",
            "اثبات": "purchase proof invoice evidence",
            "شراء": "purchase order date",
            "عطل": "fault failure issue",
            "يشتغل": "power failure does not turn on",
            "مايبرد": "refrigeration cooling performance",
            "تسريب": "leakage water safety",
            "خطر": "safety escalation stop use",
            "احتراق": "burning smoke electrical safety",
            "استثناء": "exclusions not covered",
            "مطالبه": "claim required evidence",
        }
        normalized = cls._normalize(query)
        additions = [expansion for token, expansion in aliases.items() if token in normalized]
        return f"{query} {' '.join(additions)}".strip()

    @classmethod
    def _tokens(cls, value: str) -> set[str]:
        return {token for token in re.findall(r"[\w\u0600-\u06ff]+", cls._normalize(value)) if len(token) > 1}

    @classmethod
    def _lexical_score(cls, query: str, text: str) -> float:
        query_tokens = cls._tokens(query)
        text_tokens = cls._tokens(text)
        if not query_tokens:
            return 0.0
        return len(query_tokens & text_tokens) / len(query_tokens)

    @classmethod
    def _metadata_score(cls, query: str, record: SourceRecord) -> float:
        """Small, explainable boost for section/source terms in the query."""
        query_tokens = cls._tokens(query)
        metadata_tokens = cls._tokens(f"{record.source_name} {record.section}")
        if not query_tokens or not metadata_tokens:
            return 0.0
        return min(1.0, len(query_tokens & metadata_tokens) / max(1, min(4, len(query_tokens))))

    @staticmethod
    def _diversify(ranked: list[tuple[SourceRecord, float]], limit: int) -> list[tuple[SourceRecord, float]]:
        """Avoid filling the context window with one document's repeated sections."""
        selected: list[tuple[SourceRecord, float]] = []
        source_counts: dict[str, int] = {}
        for item in ranked:
            source_id = item[0].source_id
            if source_counts.get(source_id, 0) >= 2:
                continue
            selected.append(item)
            source_counts[source_id] = source_counts.get(source_id, 0) + 1
            if len(selected) >= limit:
                break
        return selected

    def retrieve(self, query: str, tenant_id: str = "DEMO-RETAILER", region_code: str = "ALL") -> RetrievalResult:
        self._ensure_indexed()
        run_id = f"RET-SIM-{uuid4().hex[:10].upper()}"
        config_hash = hashlib.sha256(f"{settings.top_k}:{settings.min_relevance_score}:{self.store_mode}".encode()).hexdigest()[:12]
        if not self.records:
            return RetrievalResult(status="empty", retrieval_run_id=run_id, config_hash=config_hash)

        filters = {"tenant_id": tenant_id, "region_code": region_code}
        expanded_query = self._expand_query(query)
        vector_hits = self.store.search(self.embedder.embed(expanded_query), max(settings.top_k * 3, 12), filters)
        ranked: list[tuple[SourceRecord, float]] = []
        seen: set[str] = set()
        for record, dense_score in vector_hits:
            if record.chunk_id in seen:
                continue
            seen.add(record.chunk_id)
            lexical = self._lexical_score(expanded_query, record.text)
            metadata = self._metadata_score(expanded_query, record)
            combined = min(1.0, dense_score * 0.55 + lexical * 0.35 + metadata * 0.10)
            ranked.append((record, combined))
        ranked.sort(key=lambda item: item[1], reverse=True)
        selected = self._diversify(ranked, settings.top_k)
        chunks = [
            RetrievedChunk(
                chunk_id=record.chunk_id,
                source_id=record.source_id,
                source_name=record.source_name,
                document_version_id=record.document_version_id,
                section=record.section,
                text=record.text,
                score=round(score, 4),
                policy_version=record.policy_version,
                effective_from=record.effective_from,
                locale=record.locale,
                tenant_id=record.tenant_id,
                region_code=record.region_code,
            )
            for record, score in selected
            if score >= settings.min_relevance_score
        ]
        sources = [
            SourceRef(
                source_id=chunk.source_id,
                source_name=chunk.source_name,
                document_version_id=chunk.document_version_id,
                section=chunk.section,
                chunk_id=chunk.chunk_id,
                score=chunk.score,
                policy_version=chunk.policy_version,
                effective_from=chunk.effective_from,
            )
            for chunk in chunks
        ]
        status = "sufficient" if chunks else "weak"
        return RetrievalResult(
            status=status,
            chunks=chunks,
            top_score=max((chunk.score for chunk in chunks), default=0),
            sources=sources,
            retrieval_run_id=run_id,
            config_hash=config_hash,
        )
