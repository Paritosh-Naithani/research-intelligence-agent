
import json
import numpy as np
import torch
from pathlib import Path
from sentence_transformers import SentenceTransformer

BASE_DIR = Path(__file__).resolve().parent.parent

PROCESSED_DIR = BASE_DIR / "data" / "processed"
CHUNKS_PATH = PROCESSED_DIR / "chunks.json"
EMBEDDINGS_PATH = PROCESSED_DIR / "embeddings.npy"

MODEL_NAME = "sentence-transformers/all-MiniLM-L6-v2"


def load_model():

    device = "cuda" if torch.cuda.is_available() else "cpu"

    print(f"Using device: {device}")
    print(f"Loading model: {MODEL_NAME}")

    model = SentenceTransformer(
        MODEL_NAME,
        device=device
    )

    return model


def generate_embeddings():

    with open(CHUNKS_PATH, "r", encoding="utf-8") as file:
        chunks = json.load(file)

    if not chunks:
        raise ValueError("No chunks found")

    texts = [chunk["text"] for chunk in chunks]

    print(f"Total chunks: {len(texts)}")

    model = load_model()

    print("\nGenerating embeddings...")

    embeddings = model.encode(
        texts,
        batch_size=32,
        show_progress_bar=True,
        normalize_embeddings=True,
        convert_to_numpy=True
    )

    np.save(EMBEDDINGS_PATH, embeddings)

    print("\n" + "=" * 60)
    print("Embedding generation completed!")
    print(f"Total embeddings: {len(embeddings)}")
    print(f"Embedding dimensions: {embeddings.shape[1]}")
    print(f"Matrix shape: {embeddings.shape}")
    print(f"Saved to: {EMBEDDINGS_PATH}")
    print("=" * 60)


if __name__ == "__main__":
    generate_embeddings()
