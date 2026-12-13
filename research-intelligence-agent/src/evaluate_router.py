import json
import time
import argparse

from pathlib import Path
from collections import Counter
from statistics import mean

from query_router import QueryRouter


BASE_DIR = Path(__file__).resolve().parent.parent

OUTPUT_DIR = BASE_DIR / "evaluation"

ROUTES = [
    "hybrid",
    "graph",
    "graphrag",
    "external"
]


DATASET = [

    # Hybrid questions

    (
        "What is quantization?",
        "hybrid"
    ),

    (
        "Explain knowledge distillation.",
        "hybrid"
    ),

    (
        "How does pruning reduce model size?",
        "hybrid"
    ),

    (
        "What is the purpose of attention mechanisms?",
        "hybrid"
    ),

    (
        "Explain retrieval augmented generation.",
        "hybrid"
    ),

    (
        "How do transformer models process sequences?",
        "hybrid"
    ),

    (
        "What are the limitations of low-bit quantization?",
        "hybrid"
    ),

    (
        "Describe the role of embeddings in semantic search.",
        "hybrid"
    ),

    (
        "Why does model compression improve efficiency?",
        "hybrid"
    ),

    (
        "How does a cross encoder rank documents?",
        "hybrid"
    ),

    # Structured graph questions

    (
        "Which papers discuss knowledge distillation?",
        "graph"
    ),

    (
        "Which authors discuss quantization?",
        "graph"
    ),

    (
        "Which papers use pruning?",
        "graph"
    ),

    (
        "Which researchers study transformer compression?",
        "graph"
    ),

    (
        "Which papers share a common method?",
        "graph"
    ),

    (
        "Who proposed knowledge distillation?",
        "graph"
    ),

    (
        "How many papers discuss quantization?",
        "graph"
    ),

    (
        "List the papers associated with pruning.",
        "graph"
    ),

    (
        "Identify researchers working on transformer compression.",
        "graph"
    ),

    (
        "Which publications discuss BERT?",
        "graph"
    ),

    # GraphRAG questions

    (
        "Compare pruning and knowledge distillation.",
        "graphrag"
    ),

    (
        "What is the relationship between pruning and quantization?",
        "graphrag"
    ),

    (
        "Synthesize findings across papers on model compression.",
        "graphrag"
    ),

    (
        "Contrast dense and sparse retrieval.",
        "graphrag"
    ),

    (
        "Combine findings about transformer compression.",
        "graphrag"
    ),

    (
        "Explain the connections between compression techniques.",
        "graphrag"
    ),

    (
        "Compare knowledge distillation approaches across papers.",
        "graphrag"
    ),

    (
        "Integrate the evidence on model efficiency.",
        "graphrag"
    ),

    (
        "How do different studies approach quantization?",
        "graphrag"
    ),

    (
        "Summarize similarities and differences between compression methods.",
        "graphrag"
    ),

    # External questions

    (
        "Find the latest papers about retrieval augmented generation.",
        "external"
    ),

    (
        "Find recent papers about transformer compression.",
        "external"
    ),

    (
        "Search arxiv for knowledge distillation.",
        "external"
    ),

    (
        "Find new research about language models.",
        "external"
    ),

    (
        "Search the web for papers on agentic RAG.",
        "external"
    ),

    (
        "Find papers outside our corpus.",
        "external"
    ),

    (
        "Show me the latest research in quantization.",
        "external"
    ),

    (
        "Find publications from this year about graph neural networks.",
        "external"
    ),

    (
        "Discover newly published work on language models.",
        "external"
    ),

    (
        "What research has been published in the last month on RAG?",
        "external"
    )
]


def evaluate(mode):

    router = QueryRouter(mode=mode)

    records = []

    confusion = {

        expected: {

            predicted: 0

            for predicted in ROUTES
        }

        for expected in ROUTES
    }

    for index, (question, expected) in enumerate(
        DATASET,
        start=1
    ):

        start = time.perf_counter()

        result = router.route(question)

        latency = (
            time.perf_counter() - start
        )

        predicted = result["route"]

        correct = predicted == expected

        confusion[expected][predicted] += 1

        records.append({

            "question": question,

            "expected": expected,

            "predicted": predicted,

            "correct": correct,

            "latency": latency,

            "router": result.get("router")
        })

        status = "PASS" if correct else "FAIL"

        print(
            f"{index:02d}/{len(DATASET)} | "
            f"{status} | "
            f"{expected:<10} -> {predicted:<10}"
        )

        if not correct:

            print("    Question:", question)

        if mode == "llm":

            time.sleep(4)

    correct_count = sum(
        record["correct"]
        for record in records
    )

    per_route = {}

    for route in ROUTES:

        relevant_records = [

            record

            for record in records

            if record["expected"] == route
        ]

        per_route[route] = mean(
            record["correct"]
            for record in relevant_records
        )

    return {

        "mode": mode,

        "questions": len(records),

        "correct": correct_count,

        "accuracy": correct_count / len(records),

        "mean_latency": mean(
            record["latency"]
            for record in records
        ),

        "per_route_accuracy": per_route,

        "confusion_matrix": confusion,

        "reported_router_counts": dict(
            Counter(
                record["router"]
                for record in records
            )
        ),

        "details": records
    }


def print_results(result):

    print("\n" + "=" * 60)

    print("ROUTER EVALUATION")

    print("=" * 60)

    print("Mode:", result["mode"])

    print("Total questions:", result["questions"])

    print("Correct predictions:", result["correct"])

    print(
        f"Accuracy: "
        f"{result['accuracy']:.2%}"
    )

    print(
        f"Mean latency: "
        f"{result['mean_latency']:.6f}s"
    )

    print("\nPER-ROUTE ACCURACY")

    for route, accuracy in (
        result["per_route_accuracy"].items()
    ):

        print(
            f"{route:<12}: {accuracy:.2%}"
        )

    print("\nCONFUSION MATRIX")

    print(
        f"{'Actual/Predicted':<20}"
        + "".join(
            f"{route:>11}"
            for route in ROUTES
        )
    )

    for actual in ROUTES:

        print(
            f"{actual:<20}"

            + "".join(

                f"{result['confusion_matrix'][actual][predicted]:>11}"

                for predicted in ROUTES
            )
        )


def main():

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--mode",

        choices=["rules", "llm", "both"],

        default="rules"
    )

    args = parser.parse_args()

    modes = (
        ["rules", "llm"]

        if args.mode == "both"

        else [args.mode]
    )

    OUTPUT_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    for mode in modes:

        result = evaluate(mode)

        print_results(result)

        output_path = (
            OUTPUT_DIR
            / f"router_{mode}_results.json"
        )

        with open(
            output_path,
            "w",
            encoding="utf-8"
        ) as file:

            json.dump(
                result,
                file,
                indent=4
            )

        print("\nSaved:", output_path)


if __name__ == "__main__":

    main()