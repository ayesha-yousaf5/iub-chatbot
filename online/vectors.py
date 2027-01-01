"""A small vector store for free hosting: the same bge-small-en-v1.5 model, but without PyTorch and ChromaDB."""

import os
from pathlib import Path
from types import SimpleNamespace

import json
import numpy as np
from fastembed import TextEmbedding

DATA = Path(os.getenv("IUB_DATA_DIR") or Path(__file__).with_name("data"))
MODEL = "BAAI/bge-small-en-v1.5"


def embed(model: TextEmbedding, texts: list[str]) -> np.ndarray:
    vectors = np.array(list(model.embed(texts)), dtype=np.float32)
    return vectors / np.linalg.norm(vectors, axis=1, keepdims=True)


class VectorStore:
    """Has the one method of Chroma that rag/retrieval.py uses."""

    def __init__(self):
        self.chunks = json.loads((DATA / "chunks.json").read_text(encoding="utf-8"))
        self.vectors = np.load(DATA / "vectors.npy").astype(np.float32)
        self.categories = np.array([c["category"] for c in self.chunks])
        self.model = TextEmbedding(MODEL)

    def similarity_search_with_score(self, query: str, k: int = 25, filter: dict | None = None):
        distances = 2 - 2 * (self.vectors @ embed(self.model, [query])[0])      # squared distance, like Chroma
        if filter:
            distances = np.where(self.categories == filter["category"], distances, np.inf)
        best = [i for i in np.argsort(distances)[:k] if np.isfinite(distances[i])]
        return [
            (SimpleNamespace(page_content=self.chunks[i]["text"], metadata={
                key: self.chunks[i][key] for key in ("source", "category", "file_type", "file_path", "chunk_id")
            }), float(distances[i]))
            for i in best
        ]
