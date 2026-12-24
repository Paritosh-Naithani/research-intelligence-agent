import json
import re
import time

from pathlib import Path

from graph_db import GraphDB
from advanced_search import AdvancedRetriever


BASE_DIR = Path(__file__).resolve().parent.parent

CHUNKS_PATH = (
    BASE_DIR / "data" / "processed" / "chunks.json"
)


class GraphRetriever:

    def __init__(self, advanced=None):

        print("Initializing GraphRetriever...")

        self.graph = GraphDB()

        self._owns_advanced = advanced is None
        try:
            self.graph.verify_connection()
            with open(CHUNKS_PATH, encoding="utf-8") as file:
                self.chunk_map = {row["chunk_id"]: row for row in json.load(file)}
            self.advanced = AdvancedRetriever() if advanced is None else advanced
        except Exception:
            self.graph.close()
            raise

        print("GraphRetriever ready!")


    def find_query_entities(self, query):

        entities = self.graph.query("""
            MATCH (e:Entity)

            RETURN e.entity_id AS entity_id,
                   e.name AS name,
                   e.entity_type AS entity_type
        """)

        matched = []

        for entity in entities:

            name = entity["name"]

            pattern = (
                r"(?<!\w)"
                + re.escape(name)
                + r"(?!\w)"
            )

            if re.search(
                pattern,
                query,
                re.IGNORECASE
            ):

                matched.append(entity)

        return matched


    def expand_graph(
        self,
        seed_ids,
        entity_ids,
        limit=30
    ):

        cypher = """
        CALL (){

            MATCH (c:Chunk)-[:MENTIONS]->(e:Entity)

            WHERE c.chunk_id IN $seed_ids

            RETURN e

            UNION

            MATCH (e:Entity)

            WHERE e.entity_id IN $entity_ids

            RETURN e
        }

        MATCH (p:Paper)-[r]->(e)

        WHERE r.source_chunk_id IS NOT NULL

        MATCH (p)-[:HAS_CHUNK]->(c:Chunk)

        WHERE c.chunk_id = r.source_chunk_id

        RETURN c.chunk_id AS chunk_id,

               count(DISTINCT e) AS connections,

               collect(DISTINCT e.name) AS entities,

               collect(DISTINCT type(r))
                   AS relationships

        ORDER BY connections DESC,
                 chunk_id ASC

        LIMIT $limit
        """

        return self.graph.query(
            cypher,
            {
                "seed_ids": seed_ids,
                "entity_ids": entity_ids,
                "limit": limit
            }
        )


    def search(
        self,
        query,
        top_k=5,
        candidate_k=20
    ):

        if not query.strip():
            return []

        hybrid_results = (
            self.advanced.hybrid_retriever.search(
                query,
                top_k=candidate_k,
                candidate_k=candidate_k
            )
        )

        seed_ids = [
            result["chunk_id"]
            for result in hybrid_results
        ]

        matched_entities = (
            self.find_query_entities(query)
        )

        entity_ids = [
            entity["entity_id"]
            for entity in matched_entities
        ]

        graph_results = self.expand_graph(
            seed_ids,
            entity_ids
        )

        candidates = {}

        for result in hybrid_results:

            chunk = result.copy()

            chunk["candidate_origin"] = "hybrid"

            chunk["graph_connections"] = 0

            chunk["graph_entities"] = []

            chunk["graph_relationships"] = []

            candidates[
                chunk["chunk_id"]
            ] = chunk

        for result in graph_results:

            chunk_id = result["chunk_id"]

            if chunk_id not in self.chunk_map:
                continue

            if chunk_id not in candidates:

                candidates[chunk_id] = (
                    self.chunk_map[chunk_id].copy()
                )

                candidates[chunk_id][
                    "candidate_origin"
                ] = "graph"

            else:

                candidates[chunk_id][
                    "candidate_origin"
                ] = "hybrid+graph"

            candidates[chunk_id][
                "graph_connections"
            ] = result["connections"]

            candidates[chunk_id][
                "graph_entities"
            ] = result["entities"]

            candidates[chunk_id][
                "graph_relationships"
            ] = result["relationships"]

        print(
            f"Matched query entities: "
            f"{len(matched_entities)}"
        )

        print(
            f"Graph evidence chunks: "
            f"{len(graph_results)}"
        )

        print(
            f"Combined candidates: "
            f"{len(candidates)}"
        )

        final_results = (
            self.advanced.reranker.rerank(
                query,
                list(candidates.values()),
                top_k=top_k
            )
        )

        return final_results


    def close(self):

        try:

            if self._owns_advanced:
                self.advanced.close()

        finally:

            self.graph.close()


def main():

    retriever = GraphRetriever()

    print("\nGraphRAG Research Search")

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

                print(f"Rank: {rank}")

                print(
                    f"Origin: "
                    f"{result['candidate_origin']}"
                )

                print(
                    f"Graph connections: "
                    f"{result['graph_connections']}"
                )

                print(
                    f"Entities: "
                    f"{result['graph_entities']}"
                )

                print(
                    f"Relationships: "
                    f"{result['graph_relationships']}"
                )

                print(
                    f"Rerank score: "
                    f"{result['rerank_score']:.4f}"
                )

                print(f"Paper: {result['title']}")

                print(f"Page: {result['page']}")

                print(f"Text: {result['text'][:500]}")

                print(f"Source: {result['pdf_url']}")

            print(
                f"\nRetrieval time: {elapsed:.3f}s"
            )

    finally:

        retriever.close()


if __name__ == "__main__":

    main()
