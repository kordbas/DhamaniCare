from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.rag.pipeline import GovernedRAG


if __name__ == "__main__":
    rag = GovernedRAG()
    count = rag.ingest()
    print(f"Indexed {count} governed knowledge chunks using {rag.store_mode} and {rag.embedding_mode}.")
