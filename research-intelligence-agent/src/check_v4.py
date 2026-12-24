"""Paired, warm retrieval test. Uses only the project's local retrieval stack."""
import json
import math
import random
import statistics
import time
from datetime import datetime

import torch
import evaluate as ev
from advanced_search import AdvancedRetriever


def run(engine, dataset, rounds=3):
    gpu = engine.reranker.cuda
    sync = torch.cuda.synchronize if gpu else lambda: None
    methods = {
        "V3 FP32": dict(rerank_k=20, amp=False),
        "V4 AMP16" if gpu else "V4 CPU": {},
    }
    rows = {name: [] for name in methods}
    rng = random.Random(42)

    def measure(entry, options):
        sync()
        start = time.perf_counter()
        hits = engine.search(entry["question"], **options)
        sync()
        elapsed = (time.perf_counter() - start) * 1000
        ids = [h["chunk_id"] for h in hits]
        if len(set(ids)) != 5 or len(ids) != 5:
            raise ValueError("Expected five distinct results. Check the local index.")
        good = set(entry["relevant_chunk_ids"])
        return dict(question=entry["question"], ids=ids, ms=elapsed,
                    precision=ev.precision_at_k(ids, good, 5),
                    recall=ev.recall_at_k(ids, good, 5),
                    mrr=ev.reciprocal_rank(ids, good),
                    ndcg=ev.ndcg_at_k(ids, good, 5))

    for options in methods.values():
        for entry in dataset[:2]:
            measure(entry, options)
    for i in range(rounds):
        entries = list(dataset)
        rng.shuffle(entries)
        for entry in entries:
            order = list(methods)
            rng.shuffle(order)
            for name in order:
                rows[name].append(measure(entry, methods[name]))
        print(f"Completed round {i+1}/{rounds}", flush=True)

    summary = {}
    print("Method      Mean ms   P50 ms   P95 ms     P@5     R@5     MRR    NDCG")
    for name, data in rows.items():
        times = sorted(row["ms"] for row in data)
        stats = dict(mean=statistics.mean(times), p50=statistics.median(times),
                     p95=times[math.ceil(.95*len(times))-1])
        for metric in ("precision", "recall", "mrr", "ndcg"):
            stats[metric] = statistics.mean(row[metric] for row in data)
        print(f"{name:10}" + "".join(f"{v:8.3f}" for v in stats.values()))
        summary[name] = stats
    old, new = summary.values()
    print(f"Same-run speedup: {old['mean']/new['mean']:.2f}x")
    if any(new[m]+1e-9 < old[m] for m in ('precision','recall','mrr','ndcg')):
        print("Review the report. At least one quality metric fell.")
    return dict(summary=summary, records=rows, rounds=rounds, torch=str(torch.__version__),
                device=torch.cuda.get_device_name(0) if gpu else "CPU")


def main():
    questions = json.loads(ev.EVALUATION_PATH.read_text(encoding="utf-8-sig"))
    if not questions:
        raise ValueError("Empty question set")
    engine = AdvancedRetriever()
    try:
        report = run(engine, questions)
    finally:
        engine.close()
    output = ev.EVALUATION_PATH.with_name(datetime.now().strftime("v4_check_%Y%m%d_%H%M%S_%f.json"))
    output.write_text(json.dumps(report, indent=2, default=str), encoding="utf-8")
    print("Saved", output)


if __name__ == "__main__":
    main()
