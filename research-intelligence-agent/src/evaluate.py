import json
import math
import time

from pathlib import Path
from statistics import mean

from advanced_search import AdvancedRetriever


BASE_DIR = Path(__file__).resolve().parent.parent

EVALUATION_PATH = (
    BASE_DIR / "evaluation" / "questions.json"
)

OUTPUT_PATH = (
    BASE_DIR / "evaluation" / "results.json"
)

TOP_K = 5


def precision_at_k(retrieved_ids, relevant_ids, k):

    retrieved = retrieved_ids[:k]

    hits = sum(
        1 for chunk_id in retrieved
        if chunk_id in relevant_ids
    )

    return hits / k


def recall_at_k(retrieved_ids, relevant_ids, k):

    if not relevant_ids:
        return 0.0

    retrieved = set(retrieved_ids[:k])

    hits = len(
        retrieved.intersection(relevant_ids)
    )

    return hits / len(relevant_ids)


def reciprocal_rank(retrieved_ids, relevant_ids):

    for rank, chunk_id in enumerate(
        retrieved_ids,
        start=1
    ):

        if chunk_id in relevant_ids:

            return 1 / rank

    return 0.0


def ndcg_at_k(retrieved_ids, relevant_ids, k):

    dcg = 0.0

    for rank, chunk_id in enumerate(
        retrieved_ids[:k],
        start=1
    ):

        relevance = (
            1 if chunk_id in relevant_ids else 0
        )

        dcg += (
            relevance / math.log2(rank + 1)
        )

    ideal_count = min(
        len(relevant_ids),
        k
    )

    idcg = sum(
        1 / math.log2(rank + 1)
        for rank in range(1, ideal_count + 1)
    )

    return dcg / idcg if idcg else 0.0


def evaluate_method(search_function, dataset):

    records = []

    for entry in dataset:

        question = entry["question"]

        relevant_ids = set(
            entry["relevant_chunk_ids"]
        )

        start = time.perf_counter()

        results = search_function(question)

        latency = time.perf_counter() - start

        retrieved_ids = [
            result["chunk_id"]
            for result in results
        ]

        record = {
            "question": question,

            "precision_at_5": precision_at_k(
                retrieved_ids,
                relevant_ids,
                TOP_K
            ),

            "recall_at_5": recall_at_k(
                retrieved_ids,
                relevant_ids,
                TOP_K
            ),

            "reciprocal_rank_at_5": reciprocal_rank(
                retrieved_ids[:TOP_K],
                relevant_ids
            ),

            "ndcg_at_5": ndcg_at_k(
                retrieved_ids,
                relevant_ids,
                TOP_K
            ),

            "latency_seconds": latency,

            "retrieved_ids": retrieved_ids
        }

        records.append(record)

    summary = {
        "precision_at_5": mean(
            r["precision_at_5"] for r in records
        ),

        "recall_at_5": mean(
            r["recall_at_5"] for r in records
        ),

        "mrr_at_5": mean(
            r["reciprocal_rank_at_5"] for r in records
        ),

        "ndcg_at_5": mean(
            r["ndcg_at_5"] for r in records
        ),

        "average_latency_seconds": mean(
            r["latency_seconds"] for r in records
        )
    }

    return {
        "summary": summary,
        "details": records
    }


def main():

    with open(
        EVALUATION_PATH,
        "r",
        encoding="utf-8"
    ) as file:

        dataset = json.load(file)

    if not dataset:
        raise ValueError("Evaluation dataset is empty")

    retriever = AdvancedRetriever()

    hybrid = retriever.hybrid_retriever

    methods = {

        "Dense Retrieval": lambda query:
            hybrid.dense_search(
                query,
                top_k=TOP_K
            ),

        "BM25": lambda query:
            hybrid.keyword_retriever.search(
                query,
                top_k=TOP_K
            ),

        "Hybrid RRF": lambda query:
            hybrid.search(
                query,
                top_k=TOP_K
            ),

        "Hybrid + Reranking": lambda query:
            retriever.search(
                query,
                top_k=TOP_K
            )
    }

    final_results = {}

    try:

        for name, search_function in methods.items():

            print(f"\nEvaluating: {name}")

            # Warm up the retrieval method
            search_function(
                dataset[0]["question"]
            )

            final_results[name] = evaluate_method(
                search_function,
                dataset
            )

        print("\n" + "=" * 90)

        print(
            f"{'Method':<24}"
            f"{'P@5':>9}"
            f"{'R@5':>9}"
            f"{'MRR@5':>10}"
            f"{'NDCG@5':>11}"
            f"{'Latency':>12}"
        )

        print("=" * 90)

        for name, result in final_results.items():

            summary = result["summary"]

            print(
                f"{name:<24}"
                f"{summary['precision_at_5']:>9.3f}"
                f"{summary['recall_at_5']:>9.3f}"
                f"{summary['mrr_at_5']:>10.3f}"
                f"{summary['ndcg_at_5']:>11.3f}"
                f"{summary['average_latency_seconds']:>11.3f}s"
            )

        with open(
            OUTPUT_PATH,
            "w",
            encoding="utf-8"
        ) as file:

            json.dump(
                final_results,
                file,
                indent=4
            )

        print(
            f"\nEvaluation results saved to: "
            f"{OUTPUT_PATH}"
        )

    finally:

        retriever.close()


if __name__ == "__main__":

    main()