
import json
import numpy as np
from pathlib import Path
from embeddings import load_model

BASE_DIR = Path(__file__).resolve().parent.parent

PROCESSED_DIR = BASE_DIR / "data" / "processed"

with open(
    PROCESSED_DIR / "chunks.json",
    "r",
    encoding="utf-8"
) as file:
    chunks = json.load(file)

embeddings = np.load(
    PROCESSED_DIR / "embeddings.npy"
)

if len(chunks) != len(embeddings):
    raise ValueError("Chunks and embeddings do not match")

model = load_model()


def semantic_search(query, top_k=5):

    query_embedding = model.encode(
        query,
        normalize_embeddings=True
    )

    scores = embeddings @ query_embedding

    top_indices = np.argsort(scores)[::-1][:top_k]

    results = []

    for index in top_indices:

        result = chunks[index].copy()

        result["score"] = float(scores[index])

        results.append(result)

    return results


if __name__ == "__main__":

    while True:

        query = input("\nEnter research question: ")

        if query.lower() in ["exit", "quit"]:
            break

        if not query.strip():
            continue

        results = semantic_search(query)

        for rank, result in enumerate(results, start=1):

            print("\n" + "=" * 60)

            print(f"Rank: {rank}")
            print(f"Score: {result['score']:.4f}")
            print(f"Paper: {result['title']}")
            print(f"Page: {result['page']}")
            print(f"Text: {result['text'][:500]}")
            print(f"Source: {result['pdf_url']}")
