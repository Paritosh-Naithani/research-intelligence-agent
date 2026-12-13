import json

from pathlib import Path

from graph_db import GraphDB


BASE_DIR = Path(__file__).resolve().parent.parent

OUTPUT_PATH = (
    BASE_DIR
    / "evaluation"
    / "knowledge_graph_statistics.json"
)


def main():

    graph = GraphDB()

    try:

        graph.verify_connection()

        nodes = graph.query("""
            MATCH (n)

            RETURN count(n) AS total
        """)

        relationships = graph.query("""
            MATCH ()-[r]->()

            RETURN count(r) AS total
        """)

        labels = graph.query("""
            MATCH (n)

            UNWIND labels(n) AS label

            RETURN label,
                   count(*) AS count

            ORDER BY count DESC
        """)

        relationship_types = graph.query("""
            MATCH ()-[r]->()

            RETURN type(r) AS relationship,
                   count(*) AS count

            ORDER BY count DESC
        """)

        scientific_entities = graph.query("""
            MATCH (e:Entity)

            RETURN e.entity_type AS type,
                   count(*) AS count

            ORDER BY count DESC
        """)

        provenance = graph.query("""
            MATCH (:Paper)-[r]->(:Entity)

            RETURN count(r) AS extracted_relationships,

                   count(r.source_chunk_id)
                       AS relationships_with_source,

                   count(r.evidence_quote)
                       AS relationships_with_quote
        """)

        output = {

            "total_nodes": nodes[0]["total"],

            "total_relationships": (
                relationships[0]["total"]
            ),

            "node_labels": labels,

            "relationship_types": relationship_types,

            "scientific_entities": scientific_entities,

            "provenance": provenance[0]
        }

        print(
            json.dumps(
                output,
                indent=4
            )
        )

        OUTPUT_PATH.parent.mkdir(
            parents=True,
            exist_ok=True
        )

        with open(
            OUTPUT_PATH,
            "w",
            encoding="utf-8"
        ) as file:

            json.dump(
                output,
                file,
                indent=4
            )

        print("\nSaved:", OUTPUT_PATH)

    finally:

        graph.close()


if __name__ == "__main__":

    main()