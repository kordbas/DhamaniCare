from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any

from src.rag.documents import SourceRecord


@dataclass
class VectorPoint:
    record: SourceRecord
    vector: list[float]


def cosine(left: list[float], right: list[float]) -> float:
    return max(-1.0, min(1.0, sum(a * b for a, b in zip(left, right))))


class LocalVectorStore:
    def __init__(self, dimension: int):
        self.dimension = dimension
        self.points: list[VectorPoint] = []

    def upsert(self, records: list[SourceRecord], vectors: list[list[float]]) -> None:
        self.points = [VectorPoint(record, vector) for record, vector in zip(records, vectors)]

    def search(self, vector: list[float], limit: int, filters: dict[str, Any]) -> list[tuple[SourceRecord, float]]:
        candidates = []
        for point in self.points:
            record = point.record
            if any(getattr(record, key, None) != value for key, value in filters.items()):
                continue
            candidates.append((record, max(0.0, (cosine(vector, point.vector) + 1) / 2)))
        return sorted(candidates, key=lambda item: item[1], reverse=True)[:limit]


class QdrantVectorStore:
    """Optional production adapter. The app uses LocalVectorStore when Qdrant is not configured."""

    def __init__(self, url: str, api_key: str, collection: str, dimension: int):
        from qdrant_client import QdrantClient, models

        self.models = models
        self.client = QdrantClient(url=url, api_key=api_key)
        self.collection = collection
        self.dimension = dimension
        collections = {item.name for item in self.client.get_collections().collections}
        if collection not in collections:
            self.client.create_collection(
                collection_name=collection,
                vectors_config=models.VectorParams(size=dimension, distance=models.Distance.COSINE),
            )

    def upsert(self, records: list[SourceRecord], vectors: list[list[float]]) -> None:
        points = []
        for index, (record, vector) in enumerate(zip(records, vectors)):
            points.append(
                self.models.PointStruct(
                    id=index + 1,
                    vector=vector,
                    payload={
                        "source_id": record.source_id,
                        "source_name": record.source_name,
                        "document_version_id": record.document_version_id,
                        "section": record.section,
                        "policy_version": record.policy_version,
                        "effective_from": record.effective_from.isoformat(),
                        "locale": record.locale,
                        "tenant_id": record.tenant_id,
                        "region_code": record.region_code,
                        "text": record.text,
                        "chunk_id": record.chunk_id,
                    },
                )
            )
        self.client.upsert(collection_name=self.collection, points=points)

    def search(self, vector: list[float], limit: int, filters: dict[str, Any]) -> list[tuple[SourceRecord, float]]:
        must = [self.models.FieldCondition(key=key, match=self.models.MatchValue(value=value)) for key, value in filters.items()]
        result = self.client.search(
            collection_name=self.collection,
            query_vector=vector,
            query_filter=self.models.Filter(must=must),
            limit=limit,
        )
        records = []
        from datetime import date

        for item in result:
            payload = item.payload
            records.append(
                (
                    SourceRecord(
                        source_id=payload["source_id"],
                        source_name=payload["source_name"],
                        document_version_id=payload["document_version_id"],
                        section=payload["section"],
                        policy_version=payload["policy_version"],
                        effective_from=date.fromisoformat(payload["effective_from"]),
                        locale=payload["locale"],
                        tenant_id=payload["tenant_id"],
                        region_code=payload["region_code"],
                        classification="internal_demo",
                        text=payload["text"],
                        chunk_id=payload["chunk_id"],
                        text_hash="remote",
                    ),
                    float(item.score),
                )
            )
        return records
