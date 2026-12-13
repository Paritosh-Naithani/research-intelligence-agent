import json
import re
import unicodedata

from pathlib import Path
from graph_db import GraphDB


BASE_DIR = Path(__file__).resolve().parent.parent

CHUNKS_PATH = (
    BASE_DIR / "data" / "processed" / "chunks.json"
)


class StructuredGraphRetriever:

    def __init__(self, graph):

        self.graph = graph

        with open(
            CHUNKS_PATH,
            "r",
            encoding="utf-8"
        ) as file:

            chunks = json.load(file)

        self.chunk_map = {
            chunk["chunk_id"]: chunk
            for chunk in chunks
        }


    def normalize(self, text):

        text = unicodedata.normalize("NFKC", text)

        return " ".join(
            text.casefold().split()
        )


    def find_entities(self, question):

        entities = self.graph.query("""
            MATCH (e:Entity)

            RETURN e.entity_id AS entity_id,
                   e.name AS name,
                   e.normalized_name AS normalized_name,
                   e.entity_type AS entity_type
        """)

        question = self.normalize(question)

        matches = []

        for entity in entities:

            name = entity["normalized_name"]

            pattern = (
                r"(?<!\w)"
                + re.escape(name)
                + r"(?!\w)"
            )

            if re.search(pattern, question):

                matches.append(entity)

        matches.sort(
            key=lambda entity: len(
                entity["normalized_name"]
            ),
            reverse=True
        )

        return matches


    def find_related_papers(
        self,
        entity_ids,
        relationships,
        limit=30
    ):

        return self.graph.query("""
            MATCH (p:Paper)-[r]->(e:Entity)

            WHERE e.entity_id IN $entity_ids

              AND r.source_chunk_id IS NOT NULL

              AND (
                  size($relationships) = 0
                  OR type(r) IN $relationships
              )

            RETURN p.paper_id AS paper_id,

                   p.title AS title,

                   e.name AS entity,

                   e.entity_type AS entity_type,

                   type(r) AS relationship,

                   r.source_chunk_id AS chunk_id,

                   r.page AS page,

                   r.evidence_quote AS evidence,

                   p.pdf_url AS pdf_url

            ORDER BY p.title, e.name

            LIMIT $limit
        """,
        {
            "entity_ids": entity_ids,
            "relationships": relationships,
            "limit": limit
        })


    def find_related_authors(
        self,
        entity_ids,
        relationships,
        limit=30
    ):

        return self.graph.query("""
            MATCH (a:Author)
                  <-[:AUTHORED_BY]-
                  (p:Paper)-[r]->(e:Entity)

            WHERE e.entity_id IN $entity_ids

              AND r.source_chunk_id IS NOT NULL

              AND (
                  size($relationships) = 0
                  OR type(r) IN $relationships
              )

            RETURN p.paper_id AS paper_id,

                   p.title AS title,

                   collect(DISTINCT a.name) AS authors,

                   e.name AS entity,

                   type(r) AS relationship,

                   r.source_chunk_id AS chunk_id,

                   r.page AS page,

                   r.evidence_quote AS evidence,

                   p.pdf_url AS pdf_url

            ORDER BY p.title

            LIMIT $limit
        """,
        {
            "entity_ids": entity_ids,
            "relationships": relationships,
            "limit": limit
        })


    def find_shared_entities(
        self,
        entity_ids,
        limit=30
    ):

        return self.graph.query("""
            MATCH (p1:Paper)-[r1]->(e:Entity)
                  <-[r2]-(p2:Paper)

            WHERE p1.paper_id < p2.paper_id

              AND e.entity_id IN $entity_ids

              AND r1.source_chunk_id IS NOT NULL

              AND r2.source_chunk_id IS NOT NULL

            RETURN DISTINCT

                   p1.title AS paper_1,

                   p2.title AS paper_2,

                   e.name AS shared_entity,

                   type(r1) AS relationship_1,

                   type(r2) AS relationship_2,

                   r1.source_chunk_id AS chunk_id_1,

                   r2.source_chunk_id AS chunk_id_2

            LIMIT $limit
        """,
        {
            "entity_ids": entity_ids,
            "limit": limit
        })


    def select_relationships(self, question):

        question = question.casefold()

        if re.search(
            r"\b(propose|proposes|proposed|introduces|introduced)\b",
            question
        ):

            return ["PROPOSES_METHOD"]

        if re.search(
            r"\b(use|uses|used|using|employ|employs)\b",
            question
        ):

            return [
                "USES_METHOD",
                "USES_MODEL",
                "USES_DATASET"
            ]

        if re.search(
            r"\b(evaluate|evaluates|evaluated|evaluation)\b",
            question
        ):

            return ["EVALUATES_MODEL"]

        return []


    def search(self, question, limit=30):

        entities = self.find_entities(question)

        if not entities:

            return {
                "entities": [],
                "records": [],
                "sources": []
            }

        entity_ids = [
            entity["entity_id"]
            for entity in entities
        ]

        question_lower = question.casefold()

        relationships = self.select_relationships(
            question
        )

        if any(
            word in question_lower
            for word in [
                "shared",
                "same method",
                "common method",
                "same dataset",
                "common dataset"
            ]
        ):

            records = self.find_shared_entities(
                entity_ids,
                limit=limit
            )

        elif re.search(
            r"\b(authors?|researchers?)\b",
            question_lower
        ):

            records = self.find_related_authors(
                entity_ids,
                relationships,
                limit=limit
            )

        else:

            records = self.find_related_papers(
                entity_ids,
                relationships,
                limit=limit
            )

        sources = {}

        for record in records:

            for key in [
                "chunk_id",
                "chunk_id_1",
                "chunk_id_2"
            ]:

                chunk_id = record.get(key)

                if chunk_id not in self.chunk_map:
                    continue

                source = self.chunk_map[
                    chunk_id
                ].copy()

                source["retrieval_method"] = (
                    "structured_graph"
                )

                sources[chunk_id] = source

        return {
            "entities": entities,
            "records": records,
            "sources": list(sources.values())
        }


def main():

    graph = GraphDB()

    try:

        graph.verify_connection()

        retriever = StructuredGraphRetriever(graph)

        while True:

            question = input(
                "\nGraph question: "
            ).strip()

            if question.lower() in ["exit", "quit"]:
                break

            if not question:
                continue

            results = retriever.search(question)

            print("\nMatched entities:")

            for entity in results["entities"]:

                print(
                    entity["name"],
                    entity["entity_type"]
                )

            print("\nGraph records:")

            print(
                json.dumps(
                    results["records"],
                    indent=4,
                    ensure_ascii=False,
                    default=str
                )
            )

            print(
                f"\nEvidence chunks: "
                f"{len(results['sources'])}"
            )

    finally:

        graph.close()


if __name__ == "__main__":

    main()