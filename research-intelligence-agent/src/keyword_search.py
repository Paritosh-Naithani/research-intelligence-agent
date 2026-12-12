import json
import re
import numpy as np

from pathlib import Path
from rank_bm25 import BM25Okapi


BASE_DIR = Path(__file__).resolve().parent.parent

CHUNKS_PATH = (
    BASE_DIR / "data" / "processed" / "chunks.json"
)


def tokenize(text):

    return re.findall(
        r"\b\w+\b",
        text.lower()
    )


class KeywordRetriever:

    def __init__(self):

        print("Initializing BM25 search engine...")

        with open(
            CHUNKS_PATH,
            "r",
            encoding="utf-8"
        ) as file:
            self.chunks = json.load(file)

        if not self.chunks:
            raise ValueError("No chunks found")

        tokenized_corpus = [
            tokenize(chunk["text"])
            for chunk in self.chunks
        ]

        self.bm25 = BM25Okapi(
            tokenized_corpus,
            k1=1.5,
            b=0.75
        )

        print(
            f"BM25 indexed {len(self.chunks)} chunks"
        )

    def search(self, query, top_k=5):

        query_tokens = tokenize(query)

        if not query_tokens:
            return []

        scores = self.bm25.get_scores(
            query_tokens
        )

        top_indices = np.argsort(
            scores
        )[::-1][:top_k]

        results = []

        for index in top_indices:

            if scores[index] <= 0:
                continue

            result = self.chunks[index].copy()

            result["score"] = float(
                scores[index]
            )

            result["retrieval_method"] = "bm25"

            results.append(result)

        return results


def main():

    retriever = KeywordRetriever()

    print("\nBM25 Keyword Search")
    print("Type 'exit' to quit.")

    while True:

        query = input(
            "\nEnter research question: "
        ).strip()

        if query.lower() in ["exit", "quit"]:
            break

        if not query:
            continue

        results = retriever.search(query)

        if not results:
            print("No matching results found.")
            continue

        for rank, result in enumerate(
            results,
            start=1
        ):

            print("\n" + "=" * 60)

            print(f"Rank: {rank}")
            print(f"BM25 Score: {result['score']:.4f}")
            print(f"Paper: {result['title']}")
            print(f"Page: {result['page']}")
            print(f"Text: {result['text'][:500]}")
            print(f"Source: {result['pdf_url']}")


if __name__ == "__main__":

    main()