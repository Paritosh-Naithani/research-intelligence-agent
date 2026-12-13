import json

from pathlib import Path
from graph_db import GraphDB


BASE_DIR = Path(__file__).resolve().parent.parent

PAPERS_PATH = (
    BASE_DIR / "data" / "metadata" / "papers.json"
)

CHUNKS_PATH = (
    BASE_DIR / "data" / "processed" / "chunks.json"
)

BATCH_SIZE = 100


def create_constraints(graph):

    constraints = [

        """
        CREATE CONSTRAINT paper_id_unique
        IF NOT EXISTS
        FOR (p:Paper)
        REQUIRE p.paper_id IS UNIQUE
        """,

        """
        CREATE CONSTRAINT author_name_unique
        IF NOT EXISTS
        FOR (a:Author)
        REQUIRE a.name IS UNIQUE
        """,

        """
        CREATE CONSTRAINT category_name_unique
        IF NOT EXISTS
        FOR (c:Category)
        REQUIRE c.name IS UNIQUE
        """,

        """
        CREATE CONSTRAINT chunk_id_unique
        IF NOT EXISTS
        FOR (c:Chunk)
        REQUIRE c.chunk_id IS UNIQUE
        """
    ]

    for constraint in constraints:
        graph.query(constraint)

    print("Graph constraints created.")


def load_papers():

    with open(
        PAPERS_PATH,
        "r",
        encoding="utf-8"
    ) as file:

        return json.load(file)


def load_chunks():

    with open(
        CHUNKS_PATH,
        "r",
        encoding="utf-8"
    ) as file:

        return json.load(file)


def insert_papers(graph, papers):

    cypher = """
    UNWIND $papers AS paper

    MERGE (p:Paper {
        paper_id: paper.paper_id
    })

    SET p.title = paper.title,
        p.abstract = paper.abstract,
        p.published = paper.published,
        p.doi = paper.doi,
        p.pdf_url = paper.pdf_url

    FOREACH (
        author_name IN paper.authors |

        MERGE (a:Author {
            name: author_name
        })

        MERGE (p)-[:AUTHORED_BY]->(a)
    )

    FOREACH (
        category_name IN paper.categories |

        MERGE (c:Category {
            name: category_name
        })

        MERGE (p)-[:BELONGS_TO]->(c)
    )
    """

    graph.query(
        cypher,
        {"papers": papers}
    )

    print(f"Indexed {len(papers)} papers.")


def insert_chunks(graph, chunks):

    cypher = """
    UNWIND $chunks AS chunk

    MATCH (p:Paper {
        paper_id: chunk.paper_id
    })

    MERGE (c:Chunk {
        chunk_id: chunk.chunk_id
    })

    SET c.page = chunk.page

    MERGE (p)-[:HAS_CHUNK]->(c)
    """

    for start in range(
        0,
        len(chunks),
        BATCH_SIZE
    ):

        batch = chunks[
            start:start + BATCH_SIZE
        ]

        graph.query(
            cypher,
            {"chunks": batch}
        )

        print(
            f"Indexed "
            f"{min(start + BATCH_SIZE, len(chunks))}"
            f"/{len(chunks)} chunks"
        )


def print_statistics(graph):

    nodes = graph.query("""
        MATCH (n)
        UNWIND labels(n) AS label
        RETURN label, count(*) AS count
        ORDER BY label
    """)

    relationships = graph.query("""
        MATCH ()-[r]->()
        RETURN type(r) AS relationship,
               count(*) AS count
        ORDER BY relationship
    """)

    print("\n" + "=" * 60)
    print("KNOWLEDGE GRAPH STATISTICS")
    print("=" * 60)

    print("\nNodes:")

    for node in nodes:

        print(
            f"{node['label']}: "
            f"{node['count']}"
        )

    print("\nRelationships:")

    for relationship in relationships:

        print(
            f"{relationship['relationship']}: "
            f"{relationship['count']}"
        )


def main():

    graph = GraphDB()

    try:

        graph.verify_connection()

        create_constraints(graph)

        papers = load_papers()
        chunks = load_chunks()

        insert_papers(graph, papers)

        insert_chunks(graph, chunks)

        print_statistics(graph)

    finally:

        graph.close()


if __name__ == "__main__":

    main()