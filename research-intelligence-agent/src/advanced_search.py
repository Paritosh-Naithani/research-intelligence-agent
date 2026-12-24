import time

from hybrid_search import HybridRetriever
from reranker import Reranker


class AdvancedRetriever:

    def __init__(self):

        print("Initializing Advanced Retriever...")

        self.hybrid_retriever = HybridRetriever()
        self.reranker = Reranker()

        print("Advanced Retriever ready!")


    def search(self, query, top_k=5, candidate_k=20, *, rerank_k=15, amp=True):

        if not query.strip():
            return []

        if min(top_k, candidate_k, rerank_k) < 1:
            raise ValueError("Retrieval limits must be positive")
        # Fetch broadly, then score only the strongest fused candidates.
        keep = min(candidate_k, max(top_k, rerank_k))
        hybrid_results = self.hybrid_retriever.search(
            query,
            top_k=keep,
            candidate_k=candidate_k
        )

        final_results = self.reranker.rerank(
            query,
            hybrid_results,
            top_k=top_k,
            amp=amp
        )

        return final_results


    def close(self):

        self.hybrid_retriever.close()


def main():

    retriever = AdvancedRetriever()

    print("\nAdvanced Research Search")
    print("Hybrid Retrieval + Cross-Encoder Reranking")
    print("Type 'exit' to quit.")

    try:

        while True:

            query = input(
                "\nEnter research question: "
            ).strip()

            if query.lower() in ["exit", "quit"]:
                break

            if not query:
                continue

            start = time.perf_counter()

            results = retriever.search(query)

            elapsed = time.perf_counter() - start

            for rank, result in enumerate(
                results,
                start=1
            ):

                print("\n" + "=" * 60)

                print(f"Final Rank: {rank}")

                print(
                    f"Previous RRF Rank: "
                    f"{result['original_rank']}"
                )

                print(
                    f"Rerank Score: "
                    f"{result['rerank_score']:.4f}"
                )

                print(
                    f"RRF Score: "
                    f"{result['rrf_score']:.6f}"
                )

                print(f"Paper: {result['title']}")
                print(f"Page: {result['page']}")
                print(f"Text: {result['text'][:500]}")
                print(f"Source: {result['pdf_url']}")

            print(
                f"\nTotal retrieval time: "
                f"{elapsed:.3f} seconds"
            )

    finally:

        retriever.close()


if __name__ == "__main__":

    main()
