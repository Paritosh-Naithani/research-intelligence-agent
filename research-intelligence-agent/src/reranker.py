import torch
from sentence_transformers import CrossEncoder


MODEL_NAME = "cross-encoder/ms-marco-MiniLM-L6-v2"


class Reranker:

    def __init__(self):

        device = "cuda" if torch.cuda.is_available() else "cpu"

        print(f"Loading Cross-Encoder: {MODEL_NAME}")
        print(f"Reranker device: {device}")

        self.model = CrossEncoder(
            MODEL_NAME,
            device=device,
            max_length=512
        )

        print("Cross-Encoder ready!")


    def rerank(self, query, results, top_k=5):

        if not results:
            return []

        pairs = [
            (query, result["text"])
            for result in results
        ]

        scores = self.model.predict(
            pairs,
            batch_size=16,
            show_progress_bar=False
        )

        reranked_results = []

        for rank, (result, score) in enumerate(
            zip(results, scores),
            start=1
        ):

            document = result.copy()

            document["original_rank"] = rank

            document["rerank_score"] = float(score)

            document["score"] = float(score)

            document["retrieval_method"] = (
                "hybrid_reranked"
            )

            reranked_results.append(document)

        reranked_results.sort(
            key=lambda item: item["rerank_score"],
            reverse=True
        )

        return reranked_results[:top_k]