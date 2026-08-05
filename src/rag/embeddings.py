from __future__ import annotations

import hashlib
import math
import re
from abc import ABC, abstractmethod


TOKEN_RE = re.compile(r"[\w\u0600-\u06ff]+", re.UNICODE)


class Embedder(ABC):
    dimension: int

    @abstractmethod
    def embed(self, text: str) -> list[float]:
        raise NotImplementedError


class HashingEmbedder(Embedder):
    """Offline deterministic fallback for demos; production can use SentenceTransformers."""

    dimension = 384

    def embed(self, text: str) -> list[float]:
        vector = [0.0] * self.dimension
        tokens = TOKEN_RE.findall(text.lower())
        for token in tokens:
            digest = hashlib.sha256(token.encode("utf-8")).digest()
            index = int.from_bytes(digest[:4], "big") % self.dimension
            sign = 1.0 if digest[4] % 2 else -1.0
            vector[index] += sign
        norm = math.sqrt(sum(value * value for value in vector)) or 1.0
        return [value / norm for value in vector]


class SentenceTransformerEmbedder(Embedder):
    def __init__(self, model_name: str):
        from sentence_transformers import SentenceTransformer

        self.model = SentenceTransformer(model_name)
        self.dimension = int(self.model.get_sentence_embedding_dimension())

    def embed(self, text: str) -> list[float]:
        values = self.model.encode(text, normalize_embeddings=True)
        return values.tolist()


def build_embedder(provider: str, model_name: str) -> tuple[Embedder, str]:
    if provider == "sentence-transformers" and model_name:
        try:
            return SentenceTransformerEmbedder(model_name), "sentence-transformers"
        except Exception:
            pass
    return HashingEmbedder(), "local-hashing-fallback"
