"""Run from the project root with python src/benchmark_precision.py."""
import json
import math
import random
import statistics
import time
from datetime import datetime
from contextlib import nullcontext

import torch
import evaluate as ev
from advanced_search import AdvancedRetriever


def percentile(times, p):
    # Nearest rank, in milliseconds.
    return sorted(times)[math.ceil(p * len(times)) - 1]


def benchmark(retriever, dataset, rounds=5):
    model = retriever.reranker.model
    param = next(model.parameters())
    if not param.is_cuda or param.dtype != torch.float32:
        raise RuntimeError("Expected a CUDA cross-encoder with FP32 weights")
    # Depth per search engine, fused passages to rerank, precision.
    # Keep the original reranker batch size of 16 in every run.
    settings = [(depth, keep, mode) for depth, keep in
                [(20, 20), (20, 15), (15, 15), (20, 10)]
                for mode in ("FP32", "AMP16")]
    records = {key: [] for key in settings}
    rng = random.Random(42)

    def run(entry, key):
        depth, keep, mode = key
        question = entry["question"]
        # Only the cross-encoder uses automatic mixed precision.
        ctx = torch.autocast("cuda", dtype=torch.float16) if mode == "AMP16" else nullcontext()
        torch.cuda.synchronize()
        start = time.perf_counter()
        docs = retriever.hybrid_retriever.search(question, top_k=keep, candidate_k=depth)
        if not docs:
            raise RuntimeError(f"No passages for {question}")
        with ctx:
            hits = retriever.reranker.rerank(question, docs, top_k=5)
        torch.cuda.synchronize()
        elapsed = (time.perf_counter() - start) * 1000
        if not all(math.isfinite(h["rerank_score"]) for h in hits):
            raise ValueError(f"Non-finite scores for {key}")
        ids = [hit['chunk_id'] for hit in hits]
        relevant = set(entry['relevant_chunk_ids'])
        return dict(question=entry['question'], ids=ids, ms=elapsed, passages=len(docs),
                    precision=ev.precision_at_k(ids, relevant, 5),
                    recall=ev.recall_at_k(ids, relevant, 5),
                    mrr=ev.reciprocal_rank(ids[:5], relevant),
                    ndcg=ev.ndcg_at_k(ids, relevant, 5))

    for key in settings:
        for entry in dataset[:2]:
            run(entry, key)

    for i in range(rounds):
        jobs = [(entry, key) for entry in dataset for key in settings]
        rng.shuffle(jobs)
        for entry, key in jobs:
            records[key].append(run(entry, key))
        print(f'Round {i+1}/{rounds} complete', flush=True)

    results = []
    print('Depth Keep Mode   Mean_ms  P50_ms  P95_ms   P@5    R@5    MRR    NDCG')
    for (depth, keep, mode), rows in records.items():
        times = [row['ms'] for row in rows]
        metrics = {m: statistics.mean(row[m] for row in rows)
                   for m in ('precision', 'recall', 'mrr', 'ndcg')}
        avg = statistics.mean(times)
        p50, p95 = percentile(times, .50), percentile(times, .95)
        print(f'{depth:5} {keep:4} {mode:5} {avg:8.2f} {p50:7.2f} {p95:7.2f}  ' +
              '  '.join(f'{value:.3f}' for value in metrics.values()))
        results.append(dict(depth=depth, keep=keep, mode=mode, mean_ms=avg,
                            p50_ms=p50, p95_ms=p95, **metrics, rows=rows))
    return results


def main():
    if not torch.cuda.is_available():
        raise SystemExit('CUDA unavailable. Check the active Python environment.')
    dataset = json.loads(ev.EVALUATION_PATH.read_text(encoding='utf-8-sig'))
    if not dataset:
        raise ValueError('Empty question set')
    report = dict(gpu=torch.cuda.get_device_name(0), torch=str(torch.__version__),
                  cuda=torch.version.cuda, questions=len(dataset), rounds=5, seed=42)
    retriever = AdvancedRetriever()
    try:
        report['runs'] = benchmark(retriever, dataset, report['rounds'])
    finally:
        retriever.close()
    path = ev.EVALUATION_PATH.with_name(datetime.now().strftime('v4_precision_%Y%m%d_%H%M%S_%f.json'))
    path.write_text(json.dumps(report, indent=2, default=str), encoding='utf-8')
    print('Saved', path)


if __name__ == '__main__':
    main()
