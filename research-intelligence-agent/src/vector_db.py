
import json
import numpy as np
from pathlib import Path
from qdrant_client import QdrantClient
from qdrant_client.models import (
    Distance,
    VectorParams,
    PointStruct
)

BASE_DIR = Path(__file__).resolve().parent.parent

PROCESSED_DIR = BASE_DIR / "data" / "processed"
DB_PATH = BASE_DIR / "data" / "qdrant"

COLLECTION_NAME = "research_papers"


def get_client():

    return QdrantClient(path=str(DB_PATH))


def build_database():

    with open(
        PROCESSED_DIR / "chunks.json",
        "r",
        encoding="utf-8"
    ) as file:
        chunks = json.load(file)

    embeddings = np.load(
        PROCESSED_DIR / "embeddings.npy"
    )

    if not chunks or len(chunks) != len(embeddings):
        raise ValueError("Invalid chunks or embeddings")

    client = get_client()

    try:

        if client.collection_exists(COLLECTION_NAME):
            client.delete_collection(COLLECTION_NAME)

        client.create_collection(
            collection_name=COLLECTION_NAME,
            vectors_config=VectorParams(
                size=embeddings.shape[1],
                distance=Distance.COSINE
            )
        )

        print("Collection created successfully")

        batch_size = 100

        for start in range(0, len(chunks), batch_size):

            end = min(start + batch_size, len(chunks))

            points = []

            for i in range(start, end):

                point = PointStruct(
                    id=i,
                    vector=embeddings[i].tolist(),
                    payload=chunks[i]
                )

                points.append(point)

            client.upsert(
                collection_name=COLLECTION_NAME,
                points=points
            )

            print(f"Indexed {end}/{len(chunks)} chunks")

        count = client.count(
            collection_name=COLLECTION_NAME,
            exact=True
        ).count

        print("\n" + "=" * 60)
        print("Vector database created successfully!")
        print(f"Collection: {COLLECTION_NAME}")
        print(f"Total indexed points: {count}")
        print(f"Database location: {DB_PATH}")
        print("=" * 60)

    finally:
        client.close()


if __name__ == "__main__":
    build_database()
