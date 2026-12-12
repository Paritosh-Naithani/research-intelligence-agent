from embeddings import load_model
from vector_db import get_client
from vector_db import COLLECTION_NAME
from keyword_search import KeywordRetriever


class HybridRetriever:

    def __init__(self):

        print("Initializing Hybrid Retriever...")

        self.model = load_model()
        self.keyword_retriever = KeywordRetriever()
        self.client = get_client()

        print("Hybrid Retriever ready!")


    def dense_search(self, query, top_k=20):

        query_vector = self.model.encode(
            query,
            normalize_embeddings=True
        ).tolist()

        response = self.client.query_points(
            collection_name=COLLECTION_NAME,
            query=query_vector,
            limit=top_k,
            with_payload=True
        )

        results = []

        for point in response.points:

            result = point.payload.copy()

            result["score"] = float(point.score)
            result["retrieval_method"] = "dense"

            results.append(result)

        return results


    def reciprocal_rank_fusion(
        self,
        dense_results,
        keyword_results,
        k=60
    ):

        fused_scores = {}
        documents = {}

        ranked_lists = [
            ("dense", dense_results),
            ("bm25", keyword_results)
        ]

        for method, results in ranked_lists:

            for rank, result in enumerate(
                results,
                start=1
            ):

                chunk_id = result["chunk_id"]

                if chunk_id not in fused_scores:

                    fused_scores[chunk_id] = 0.0

                    documents[chunk_id] = result.copy()

                    documents[chunk_id]["dense_rank"] = None
                    documents[chunk_id]["bm25_rank"] = None

                    documents[chunk_id]["dense_score"] = None
                    documents[chunk_id]["bm25_score"] = None

                fused_scores[chunk_id] += 1 / (k + rank)

                documents[chunk_id][f"{method}_rank"] = rank

                documents[chunk_id][f"{method}_score"] = (
                    result["score"]
                )

        sorted_ids = sorted(
            fused_scores,
            key=fused_scores.get,
            reverse=True
        )

        fused_results = []

        for chunk_id in sorted_ids:

            document = documents[chunk_id]

            document["rrf_score"] = fused_scores[chunk_id]

            document["score"] = fused_scores[chunk_id]

            document["retrieval_method"] = "hybrid"

            fused_results.append(document)

        return fused_results


    def search(self, query, top_k=5, candidate_k=20):

        if not query.strip():
            return []

        if top_k < 1 or candidate_k < top_k:
            raise ValueError("Invalid retrieval limits")

        dense_results = self.dense_search(
            query,
            top_k=candidate_k
        )

        keyword_results = self.keyword_retriever.search(
            query,
            top_k=candidate_k
        )

        fused_results = self.reciprocal_rank_fusion(
            dense_results,
            keyword_results
        )

        return fused_results[:top_k]


    def close(self):

        self.client.close()


def main():

    retriever = HybridRetriever()

    print("\nHybrid Research Search")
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

            results = retriever.search(query)

            if not results:
                print("No results found.")
                continue

            for rank, result in enumerate(
                results,
                start=1
            ):

                print("\n" + "=" * 60)

                print(f"Final Rank: {rank}")
                print(f"RRF Score: {result['rrf_score']:.6f}")

                print(f"Dense Rank: {result['dense_rank']}")
                print(f"BM25 Rank: {result['bm25_rank']}")

                print(f"Dense Score: {result['dense_score']}")
                print(f"BM25 Score: {result['bm25_score']}")

                print(f"Paper: {result['title']}")
                print(f"Page: {result['page']}")
                print(f"Text: {result['text'][:500]}")
                print(f"Source: {result['pdf_url']}")

    finally:

        retriever.close()


if __name__ == "__main__":

    main()