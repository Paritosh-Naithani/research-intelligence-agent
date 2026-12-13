import json
import math
import time

from pathlib import Path
from statistics import mean

from graph_retrieval import GraphRetriever


BASE_DIR = Path(__file__).resolve().parent.parent

EVALUATION_DIR = BASE_DIR / "evaluation"

QUESTIONS_PATH = EVALUATION_DIR / "questions.json"

OUTPUT_PATH = EVALUATION_DIR / "graph_results.json"

TOP_K = 5

CANDIDATE_K = 20


def precision_at_k(retrieved, relevant, k):

    retrieved = retrieved[:k]

    hits = sum(
        chunk_id in relevant
        for chunk_id in retrieved
    )

    return hits / k


def recall_at_k(retrieved, relevant, k):

    if not relevant:
        return 0.0

    retrieved = retrieved[:k]

    hits = len(
        set(retrieved).intersection(relevant)
    )

    return hits / len(relevant)


def reciprocal_rank(retrieved, relevant, k):

    for rank, chunk_id in enumerate(
        retrieved[:k],
        start=1
    ):

        if chunk_id in relevant:

            return 1.0 / rank

    return 0.0


def ndcg_at_k(retrieved, relevant, k):

    dcg = 0.0

    for rank, chunk_id in enumerate(
        retrieved[:k],
        start=1
    ):

        relevance = int(
            chunk_id in relevant
        )

        dcg += (
            relevance / math.log2(rank + 1)
        )

    ideal_hits = min(
        len(relevant),
        k
    )

    idcg = sum(
        1.0 / math.log2(rank + 1)

        for rank in range(
            1,
            ideal_hits + 1
        )
    )

    if idcg == 0:
        return 0.0

    return dcg / idcg


def calculate_metrics(results, relevant):

    retrieved = [
        result["chunk_id"]
        for result in results
    ]

    return {

        "precision": precision_at_k(
            retrieved,
            relevant,
            TOP_K
        ),

        "recall": recall_at_k(
            retrieved,
            relevant,
            TOP_K
        ),

        "mrr": reciprocal_rank(
            retrieved,
            relevant,
            TOP_K
        ),

        "ndcg": ndcg_at_k(
            retrieved,
            relevant,
            TOP_K
        )
    }


def evaluate_method(
    name,
    search_function,
    questions
):

    print("\n" + "=" * 70)

    print("Evaluating:", name)

    print("=" * 70)

    records = []

    for index, item in enumerate(
        questions,
        start=1
    ):

        question = item["question"]

        relevant = set(
            item["relevant_chunk_ids"]
        )

        print(
            f"\nQuestion {index}/{len(questions)}"
        )

        print(question)

        start = time.perf_counter()

        results = search_function(question)

        latency = (
            time.perf_counter() - start
        )

        metrics = calculate_metrics(
            results,
            relevant
        )

        retrieved_ids = [
            result["chunk_id"]
            for result in results
        ]

        graph_only = sum(
            result.get("candidate_origin") == "graph"
            for result in results
        )

        graph_connected = sum(
            result.get("candidate_origin")
            in {"graph", "hybrid+graph"}
            for result in results
        )

        distinct_papers = len({
            result["paper_id"]
            for result in results
        })

        records.append({

            "question": question,

            **metrics,

            "latency": latency,

            "graph_only_results": graph_only,

            "graph_connected_results": graph_connected,

            "distinct_papers": distinct_papers,

            "retrieved_ids": retrieved_ids
        })

        print(
            f"P@5: {metrics['precision']:.3f} | "
            f"R@5: {metrics['recall']:.3f} | "
            f"Latency: {latency:.3f}s"
        )

    summary = {

        "precision": mean(
            record["precision"]
            for record in records
        ),

        "recall": mean(
            record["recall"]
            for record in records
        ),

        "mrr": mean(
            record["mrr"]
            for record in records
        ),

        "ndcg": mean(
            record["ndcg"]
            for record in records
        ),

        "latency": mean(
            record["latency"]
            for record in records
        ),

        "average_distinct_papers": mean(
            record["distinct_papers"]
            for record in records
        ),

        "average_graph_only_results": mean(
            record["graph_only_results"]
            for record in records
        ),

        "average_graph_connected_results": mean(
            record["graph_connected_results"]
            for record in records
        )
    }

    return {

        "summary": summary,

        "details": records
    }


def print_summary(results):

    print("\n" + "=" * 90)

    print("RETRIEVAL BENCHMARK")

    print("=" * 90)

    print(
        f"{'Method':<23}"
        f"{'P@5':>9}"
        f"{'R@5':>9}"
        f"{'MRR@5':>10}"
        f"{'NDCG@5':>10}"
        f"{'Latency':>12}"
        f"{'Papers':>9}"
    )

    for method, result in results.items():

        summary = result["summary"]

        print(
            f"{method:<23}"
            f"{summary['precision']:>9.3f}"
            f"{summary['recall']:>9.3f}"
            f"{summary['mrr']:>10.3f}"
            f"{summary['ndcg']:>10.3f}"
            f"{summary['latency']:>11.3f}s"
            f"{summary['average_distinct_papers']:>9.2f}"
        )


def main():

    with open(
        QUESTIONS_PATH,
        "r",
        encoding="utf-8"
    ) as file:

        questions = json.load(file)

    if not questions:

        raise ValueError(
            "Evaluation dataset is empty."
        )

    retriever = GraphRetriever()

    advanced = retriever.advanced

    hybrid = advanced.hybrid_retriever

    methods = {

        "Dense": lambda query:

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
                top_k=TOP_K,
                candidate_k=CANDIDATE_K
            ),

        "Hybrid + Reranking": lambda query:

            advanced.search(
                query,
                top_k=TOP_K,
                candidate_k=CANDIDATE_K
            ),

        "GraphRAG + Reranking": lambda query:

            retriever.search(
                query,
                top_k=TOP_K,
                candidate_k=CANDIDATE_K
            )
    }

    results = {}

    try:

        print("\nWarming up retrieval methods...")

        warmup_question = questions[0]["question"]

        for search_function in methods.values():

            search_function(warmup_question)

        for name, search_function in methods.items():

            results[name] = evaluate_method(
                name,
                search_function,
                questions
            )

        print_summary(results)

        output = {

            "configuration": {

                "top_k": TOP_K,

                "candidate_k": CANDIDATE_K,

                "number_of_questions": len(questions),

                "relevance_labels": "V2 pooled LLM judge labels"
            },

            "results": results
        }

        EVALUATION_DIR.mkdir(
            parents=True,
            exist_ok=True
        )

        with open(
            OUTPUT_PATH,
            "w",
            encoding="utf-8"
        ) as file:

            json.dump(
                output,
                file,
                indent=4
            )

        print(
            "\nResults saved to:",
            OUTPUT_PATH
        )

    finally:

        retriever.close()


if __name__ == "__main__":

    main()