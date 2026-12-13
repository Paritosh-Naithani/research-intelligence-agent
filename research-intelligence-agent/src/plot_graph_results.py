import json

from pathlib import Path

import matplotlib.pyplot as plt

import numpy as np


BASE_DIR = Path(__file__).resolve().parent.parent

EVALUATION_DIR = BASE_DIR / "evaluation"


def load_json(path):

    with open(
        path,
        "r",
        encoding="utf-8"
    ) as file:

        return json.load(file)


def plot_retrieval_metrics(results):

    methods = list(results.keys())

    metrics = [
        "precision",
        "recall",
        "mrr",
        "ndcg"
    ]

    labels = [
        "Precision@5",
        "Recall@5",
        "MRR@5",
        "NDCG@5"
    ]

    x = np.arange(len(metrics))

    width = 0.15

    fig, ax = plt.subplots(
        figsize=(12, 7)
    )

    for index, method in enumerate(methods):

        values = [

            results[method]["summary"][metric]

            for metric in metrics
        ]

        offset = (
            index - (len(methods) - 1) / 2
        ) * width

        ax.bar(
            x + offset,
            values,
            width,
            label=method
        )

    ax.set_title(
        "Research Intelligence Agent: Retrieval Quality"
    )

    ax.set_ylabel("Metric score")

    ax.set_xticks(x)

    ax.set_xticklabels(labels)

    ax.set_ylim(0, 1.05)

    ax.legend()

    ax.grid(
        axis="y",
        alpha=0.25
    )

    fig.tight_layout()

    fig.savefig(
        EVALUATION_DIR / "v3_retrieval_quality.png",
        dpi=200
    )

    plt.close(fig)


def plot_latency(results):

    methods = list(results.keys())

    latencies = [

        results[method]["summary"]["latency"]

        for method in methods
    ]

    fig, ax = plt.subplots(
        figsize=(11, 6)
    )

    bars = ax.barh(
        methods,
        latencies
    )

    for bar, value in zip(bars, latencies):

        ax.text(
            value,
            bar.get_y() + bar.get_height() / 2,

            f" {value:.3f}s",

            va="center"
        )

    ax.set_title(
        "Mean Retrieval Latency"
    )

    ax.set_xlabel("Seconds")

    ax.set_xlim(
        0,
        max(latencies) * 1.25
    )

    fig.tight_layout()

    fig.savefig(
        EVALUATION_DIR / "v3_retrieval_latency.png",
        dpi=200
    )

    plt.close(fig)


def plot_diversity(results):

    methods = list(results.keys())

    diversity = [

        results[method]["summary"][
            "average_distinct_papers"
        ]

        for method in methods
    ]

    fig, ax = plt.subplots(
        figsize=(11, 6)
    )

    ax.barh(
        methods,
        diversity
    )

    ax.set_title(
        "Average Distinct Papers in Top-5 Results"
    )

    ax.set_xlabel(
        "Number of distinct papers"
    )

    ax.set_xlim(0, 5.2)

    fig.tight_layout()

    fig.savefig(
        EVALUATION_DIR / "v3_source_diversity.png",
        dpi=200
    )

    plt.close(fig)


def plot_router(mode):

    path = (
        EVALUATION_DIR
        / f"router_{mode}_results.json"
    )

    if not path.exists():
        return

    result = load_json(path)

    confusion = result["confusion_matrix"]

    routes = list(confusion.keys())

    matrix = np.array([

        [
            confusion[actual][predicted]

            for predicted in routes
        ]

        for actual in routes
    ])

    fig, ax = plt.subplots(
        figsize=(7, 6)
    )

    image = ax.imshow(matrix)

    for row in range(len(routes)):

        for column in range(len(routes)):

            ax.text(
                column,
                row,
                str(matrix[row, column]),
                ha="center",
                va="center",
                color=(
                    "white"

                    if matrix[row, column] < matrix.max() / 2

                    else "black"
                )
            )

    ax.set_xticks(
        range(len(routes))
    )

    ax.set_yticks(
        range(len(routes))
    )

    ax.set_xticklabels(routes)

    ax.set_yticklabels(routes)

    ax.set_xlabel("Predicted route")

    ax.set_ylabel("Expected route")

    ax.set_title(
        f"{mode.upper()} Router Confusion Matrix"
    )

    fig.colorbar(image, ax=ax)

    fig.tight_layout()

    fig.savefig(

        EVALUATION_DIR

        / f"router_{mode}_confusion.png",

        dpi=200
    )

    plt.close(fig)


def main():

    data = load_json(
        EVALUATION_DIR / "graph_results.json"
    )

    results = data["results"]

    plot_retrieval_metrics(results)

    plot_latency(results)

    plot_diversity(results)

    plot_router("rules")

    plot_router("llm")

    print(
        "All available benchmark plots generated."
    )


if __name__ == "__main__":

    main()