import os
import certifi
from pathlib import Path
from dotenv import load_dotenv
from neo4j import GraphDatabase


BASE_DIR = Path(__file__).resolve().parent.parent

load_dotenv(
    BASE_DIR / ".env",
    override=True
)
os.environ.setdefault(
    "SSL_CERT_FILE",
    certifi.where()
)

class GraphDB:

    def __init__(self):

        uri = os.getenv("NEO4J_URI")
        username = os.getenv("NEO4J_USERNAME")
        password = os.getenv("NEO4J_PASSWORD")

        if not all([uri, username, password]):
            raise ValueError(
                "Missing Neo4j credentials in .env"
            )

        self.driver = GraphDatabase.driver(
            uri,
            auth=(username, password)
        )

    def verify_connection(self):

        self.driver.verify_connectivity()

        print("Neo4j connection successful!")

    def query(self, cypher_query, parameters=None):

        with self.driver.session() as session:

            result = session.run(
                cypher_query,
                parameters or {}
            )

            return [
                record.data()
                for record in result
            ]

    def close(self):

        self.driver.close()


def main():

    graph = GraphDB()

    try:

        graph.verify_connection()

        result = graph.query(
            "RETURN 1 AS connection_test"
        )

        print(result)

    finally:

        graph.close()


if __name__ == "__main__":

    main()