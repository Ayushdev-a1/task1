import argparse
import json
import os
import random
import re
from statistics import mean, median

import faiss
import numpy as np
from sentence_transformers import SentenceTransformer


BASE_DIR = os.path.dirname(os.path.abspath(__file__))
INDEX_PATH = os.path.join(BASE_DIR, "rag_index.faiss")
DOCSTORE_PATH = os.path.join(BASE_DIR, "documents.json")

MODEL_NAME = "all-MiniLM-L6-v2"


def ensure_assets() -> tuple[faiss.Index, list[str]]:
    if not os.path.exists(INDEX_PATH) or not os.path.exists(DOCSTORE_PATH):
        raise RuntimeError("RAG assets not found. Run `python -m rag.ingest` first.")

    index = faiss.read_index(INDEX_PATH)
    with open(DOCSTORE_PATH, "r", encoding="utf-8") as f:
        docs = json.load(f)

    if not isinstance(docs, list) or not docs:
        raise RuntimeError("documents.json is empty or invalid.")
    return index, docs


def normalize_batch(vectors: np.ndarray) -> np.ndarray:
    vectors = np.array(vectors, dtype="float32")
    if vectors.ndim == 1:
        vectors = vectors.reshape(1, -1)
    faiss.normalize_L2(vectors)
    return vectors


def create_pseudo_query(chunk: str) -> str:
    sentences = re.split(r"(?<=[.!?])\s+", chunk.strip())
    query = sentences[0] if sentences and sentences[0].strip() else chunk[:160]
    query = re.sub(r"\s+", " ", query).strip()
    return query[:160]


def pick_threshold(scores: list[float], labels: list[int]) -> tuple[float, float, float, float]:
    candidates = sorted(set(round(x, 4) for x in scores))
    if not candidates:
        return 0.35, 0.0, 0.0, 0.0

    best_threshold = candidates[0]
    best_f1 = -1.0
    best_precision = 0.0
    best_recall = 0.0

    for threshold in candidates:
        tp = fp = fn = 0
        for s, y in zip(scores, labels):
            pred = 1 if s >= threshold else 0
            if pred == 1 and y == 1:
                tp += 1
            elif pred == 1 and y == 0:
                fp += 1
            elif pred == 0 and y == 1:
                fn += 1

        precision = tp / (tp + fp) if (tp + fp) else 0.0
        recall = tp / (tp + fn) if (tp + fn) else 0.0
        if precision + recall == 0:
            f1 = 0.0
        else:
            f1 = 2 * precision * recall / (precision + recall)

        if f1 > best_f1:
            best_f1 = f1
            best_threshold = threshold
            best_precision = precision
            best_recall = recall

    return best_threshold, best_f1, best_precision, best_recall


def main():
    parser = argparse.ArgumentParser(
        description="Estimate a data-driven RAG similarity threshold."
    )
    parser.add_argument(
        "--samples",
        type=int,
        default=200,
        help="Number of chunks to sample for pseudo-query generation.",
    )
    parser.add_argument(
        "--seed",
        type=int,
        default=42,
        help="Random seed for repeatability.",
    )
    args = parser.parse_args()

    random.seed(args.seed)
    index, docs = ensure_assets()
    model = SentenceTransformer(MODEL_NAME)

    if len(docs) < 4:
        raise RuntimeError("Need at least 4 chunks for threshold tuning.")

    sample_size = min(args.samples, len(docs))
    sample_indices = random.sample(range(len(docs)), sample_size)

    positive_queries = [create_pseudo_query(docs[i]) for i in sample_indices]
    positive_vectors = normalize_batch(model.encode(positive_queries))
    pos_scores, _ = index.search(positive_vectors, 1)
    pos_scores = [float(row[0]) for row in pos_scores]

    negative_queries = []
    for i in sample_indices:
        j = random.randrange(len(docs))
        while j == i:
            j = random.randrange(len(docs))
        negative_queries.append(create_pseudo_query(docs[j]))

    negative_vectors = normalize_batch(model.encode(negative_queries))
    neg_scores, _ = index.search(negative_vectors, 1)
    neg_scores = [float(row[0]) for row in neg_scores]

    all_scores = pos_scores + neg_scores
    labels = [1] * len(pos_scores) + [0] * len(neg_scores)

    threshold, f1, precision, recall = pick_threshold(all_scores, labels)

    print("Threshold tuning results")
    print(f"- total_chunks: {len(docs)}")
    print(f"- sampled_chunks: {sample_size}")
    print(f"- positives_mean: {mean(pos_scores):.4f}")
    print(f"- positives_median: {median(pos_scores):.4f}")
    print(f"- negatives_mean: {mean(neg_scores):.4f}")
    print(f"- negatives_median: {median(neg_scores):.4f}")
    print(f"- recommended_threshold: {threshold:.4f}")
    print(f"- estimated_f1: {f1:.4f}")
    print(f"- estimated_precision: {precision:.4f}")
    print(f"- estimated_recall: {recall:.4f}")
    print("")
    print(f"Set this in env: RAG_MIN_SIMILARITY={threshold:.4f}")


if __name__ == "__main__":
    main()
