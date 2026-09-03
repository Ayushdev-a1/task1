import os
import json
import numpy as np
import faiss
from sentence_transformers import SentenceTransformer

# -------------------- PATHS --------------------

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

INDEX_PATH = os.path.join(BASE_DIR, "rag_index.faiss")
DOCSTORE_PATH = os.path.join(BASE_DIR, "documents.json")

MODEL_NAME = "all-MiniLM-L6-v2"
_model: SentenceTransformer | None = None
_index = None
_documents: list[str] | None = None


def get_rag_status() -> dict:
    index_exists = os.path.exists(INDEX_PATH)
    docstore_exists = os.path.exists(DOCSTORE_PATH)
    return {
        "index_exists": index_exists,
        "docstore_exists": docstore_exists,
        "assets_exist": index_exists and docstore_exists,
        "index_path": INDEX_PATH,
        "docstore_path": DOCSTORE_PATH,
        "loaded": _model is not None and _index is not None and _documents is not None,
    }


def _ensure_loaded() -> None:
    global _model, _index, _documents
    if _model is not None and _index is not None and _documents is not None:
        return

    if not os.path.exists(INDEX_PATH) or not os.path.exists(DOCSTORE_PATH):
        raise RuntimeError("RAG assets not found. Run `python -m rag.ingest` first.")

    _index = faiss.read_index(INDEX_PATH)
    with open(DOCSTORE_PATH, "r", encoding="utf-8") as f:
        docs = json.load(f)
    if not isinstance(docs, list):
        raise RuntimeError("RAG docstore is invalid. Expected a JSON list of chunks.")
    _documents = docs

    _model = SentenceTransformer(MODEL_NAME)

# -------------------- RETRIEVAL --------------------

def retrieve_context_with_scores(
    query: str,
    k: int = 3,
    min_similarity: float = 0.35,
) -> list[tuple[str, float]]:
    """
    Retrieves top-k relevant chunks for a query with cosine-like similarity scores.
    """

    _ensure_loaded()
    assert _model is not None
    assert _index is not None
    assert _documents is not None

    # Encode query
    query_embedding = _model.encode(query)

    # Normalize to 2D array: (1, dim)
    query_embedding = np.array(query_embedding, dtype="float32")
    if query_embedding.ndim == 1:
        query_embedding = query_embedding.reshape(1, -1)

    faiss.normalize_L2(query_embedding)

    # FAISS search
    similarities, indices = _index.search(query_embedding, k)

    results = []
    for rank, idx in enumerate(indices[0]):
        score = float(similarities[0][rank])
        if score < min_similarity:
            continue
        if 0 <= idx < len(_documents):
            results.append((_documents[idx], score))

    return results


def retrieve_context(query: str, k: int = 3, min_similarity: float = 0.35) -> list[str]:
    """
    Backward-compatible retrieval helper returning only text chunks.
    """
    scored_results = retrieve_context_with_scores(
        query=query,
        k=k,
        min_similarity=min_similarity,
    )
    return [chunk for chunk, _ in scored_results]
