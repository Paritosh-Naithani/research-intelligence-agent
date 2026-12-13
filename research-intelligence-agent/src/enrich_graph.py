import json
import unicodedata

from pathlib import Path
from graph_db import GraphDB


BASE_DIR = Path(__file__).resolve().parent.parent

ENTITIES_PATH = (
    BASE_DIR / "data" / "processed" / "entities.json"
)


ALLOWED_RELATIONSHIPS = {
    "Method": {
        "USES_METHOD",
        "PROPOSES_METHOD",
        "DISCUSSES_METHOD"
    },
    "Model": {
        "USES_MODEL",
        "EVALUATES_MODEL",
        "DISCUSSES_MODEL"
    },
    "Dataset": {
        "USES_DATASET",
        "DISCUSSES_DATASET"
    },
    "Topic": {
        "DISCUSSES_TOPIC"
    }
}


def normalize_entity(name):

    name = unicodedata.normalize(
        "NFKC",
        name
    )

    name = " ".join(name.split())

    return name.casefold()


def create_constraints(graph):

    graph.query("""
        CREATE CONSTRAINT entity_id_unique
        IF NOT EXISTS

        FOR (e:Entity)

        REQUIRE e.entity_id IS UNIQUE
    """)

    print("Entity constraints created.")


def insert_entity(graph, paper_id, entity):

    entity_type = entity["type"]

    relationship = entity["relationship"]

    if entity_type not in ALLOWED_RELATIONSHIPS:
        return

    if relationship not in (
        ALLOWED_RELATIONSHIPS[entity_type]
    ):
        return

    normalized_name = normalize_entity(
        entity["name"]
    )

    entity_id = (
        f"{entity_type}:{normalized_name}"
    )

    cypher = f"""
    MATCH (p:Paper {{
        paper_id: $paper_id
    }})

    MATCH (p)-[:HAS_CHUNK]->(c:Chunk {{
        chunk_id: $source_chunk_id
    }})

    MERGE (e:Entity:{entity_type} {{
        entity_id: $entity_id
    }})

    ON CREATE SET
        e.name = $name,
        e.normalized_name = $normalized_name,
        e.entity_type = $entity_type

    MERGE (p)-[r:{relationship} {{
        source_chunk_id: $source_chunk_id
    }}]->(e)

    SET r.page = $page,
        r.evidence_quote = $evidence_quote,
        r.extraction_method = "llm"

    MERGE (c)-[:MENTIONS]->(e)

    RETURN e.entity_id AS entity_id
    """

    return graph.query(
        cypher,
        {
            "paper_id": paper_id,
            "source_chunk_id": entity[
                "source_chunk_id"
            ],
            "entity_id": entity_id,
            "name": entity["name"],
            "normalized_name": normalized_name,
            "entity_type": entity_type,
            "page": entity["page"],
            "evidence_quote": entity[
                "evidence_quote"
            ]
        }
    )


def print_statistics(graph):

    nodes = graph.query("""
        MATCH (e:Entity)

        RETURN e.entity_type AS type,
               count(*) AS count

        ORDER BY type
    """)

    relationships = graph.query("""
        MATCH ()-[r]->()

        RETURN type(r) AS relationship,
               count(*) AS count

        ORDER BY relationship
    """)

    print("\nENTITY STATISTICS")

    for node in nodes:

        print(
            f"{node['type']}: "
            f"{node['count']}"
        )

    print("\nRELATIONSHIP STATISTICS")

    for relation in relationships:

        print(
            f"{relation['relationship']}: "
            f"{relation['count']}"
        )


def main():

    with open(
        ENTITIES_PATH,
        "r",
        encoding="utf-8"
    ) as file:

        papers = json.load(file)

    graph = GraphDB()

    inserted = 0

    try:

        graph.verify_connection()

        create_constraints(graph)

        for index, paper in enumerate(
            papers,
            start=1
        ):

            print(
                f"\nProcessing paper "
                f"{index}/{len(papers)}"
            )

            for entity in paper["entities"]:

                result = insert_entity(
                    graph,
                    paper["paper_id"],
                    entity
                )

                if result:
                    inserted += 1

            print(
                f"Processed relationships: "
                f"{inserted}"
            )

        print_statistics(graph)

    finally:

        graph.close()


if __name__=="__main__":

    main()