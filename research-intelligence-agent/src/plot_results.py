import json
import numpy as np
import matplotlib.pyplot as plt

from pathlib import Path


BASE_DIR = Path(__file__).resolve().parent.parent

EVALUATION_DIR = BASE_DIR / "evaluation"

with open(
    EVALUATION_DIR / "results.json",
    "r",
    encoding="utf-8"
) as file:

    results = json.load(file)

methods = list(results.keys())

metrics = [
    "precision_at_5",
    "recall_at_5",
    "mrr_at_5",
    "ndcg_at_5"
]

labels = [
    "Precision@5",
    "Recall@5",
    "MRR@5",
    "NDCG@5"
]

x = np.arange(len(methods))

width = 0.18

plt.figure(figsize=(12, 6))

for index, metric in enumerate(metrics):

    values = [
        results[method]["summary"][metric]
        for method in methods
    ]

    plt.bar(
        x + (index - 1.5) * width,
        values,
        width,
        label=labels[index]
    )

plt.xticks(x, methods)
plt.ylabel("Score")
plt.ylim(0, 1.05)

plt.title(
    "Research Intelligence Agent - Retrieval Benchmark"
)

plt.legend()
plt.tight_layout()

plt.savefig(
    EVALUATION_DIR / "retrieval_benchmark.png",
    dpi=200
)

plt.show()


latencies = [
    results[method]["summary"][
        "average_latency_seconds"
    ]
    for method in methods
]

plt.figure(figsize=(10, 5))

plt.bar(methods, latencies)

plt.ylabel("Latency (seconds)")
plt.title("Retrieval Latency Comparison")

plt.tight_layout()

plt.savefig(
    EVALUATION_DIR / "latency_benchmark.png",
    dpi=200
)

plt.show()