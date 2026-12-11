
import pymupdf
import json
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent

METADATA_PATH = BASE_DIR / "data" / "metadata" / "papers.json"
PROCESSED_DIR = BASE_DIR / "data" / "processed"

PROCESSED_DIR.mkdir(parents=True, exist_ok=True)

CHUNK_SIZE = 200
CHUNK_OVERLAP = 40


def extract_text(pdf_path):
    pages = []

    with pymupdf.open(pdf_path) as document:
        for page_number, page in enumerate(document, start=1):
            text = page.get_text(sort=True)

            text = " ".join(text.split())

            if text:
                pages.append({
                    "page": page_number,
                    "text": text
                })

    return pages


def chunk_text(text, chunk_size=CHUNK_SIZE,
               overlap=CHUNK_OVERLAP):

    words = text.split()
    chunks = []

    stride = chunk_size - overlap

    for start in range(0, len(words), stride):

        end = start + chunk_size

        chunk = " ".join(words[start:end])

        if chunk:
            chunks.append(chunk)

        if end >= len(words):
            break

    return chunks


def process_papers():

    with open(METADATA_PATH, "r", encoding="utf-8") as file:
        papers = json.load(file)

    all_chunks = []
    processed_papers = 0

    for paper in papers:

        if not paper.get("downloaded"):
            continue

        pdf_path = BASE_DIR / paper["local_path"]

        if not pdf_path.exists():
            continue

        print(f"\nProcessing: {paper['title']}")

        try:
            pages = extract_text(pdf_path)

            chunk_count = 0
            paper_chunks = []

            for page in pages:

                chunks = chunk_text(page["text"])

                for chunk in chunks:

                    chunk_count += 1

                    chunk_data = {
                        "chunk_id": (
                            f"{paper['paper_id']}_{chunk_count}"
                        ),
                        "paper_id": paper["paper_id"],
                        "title": paper["title"],
                        "authors": paper["authors"],
                        "page": page["page"],
                        "text": chunk,
                        "published": paper["published"],
                        "pdf_url": paper["pdf_url"],
                        "doi": paper.get("doi")
                    }

                    paper_chunks.append(chunk_data)

            if paper_chunks:
                all_chunks.extend(paper_chunks)
                processed_papers += 1

            print(f"Pages extracted: {len(pages)}")
            print(f"Chunks created: {chunk_count}")

        except Exception as e:
            print(f"Processing failed: {e}")

    output_path = PROCESSED_DIR / "chunks.json"

    with open(output_path, "w", encoding="utf-8") as file:
        json.dump(
            all_chunks,
            file,
            indent=4,
            ensure_ascii=False
        )

    print("\n" + "=" * 60)
    print("Ingestion completed!")
    print(f"Papers processed: {processed_papers}")
    print(f"Total chunks: {len(all_chunks)}")
    print(f"Chunks saved to: {output_path}")
    print("=" * 60)


if __name__ == "__main__":
    process_papers()

import pymupdf
import json
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent

METADATA_PATH = BASE_DIR / "data" / "metadata" / "papers.json"
PROCESSED_DIR = BASE_DIR / "data" / "processed"

PROCESSED_DIR.mkdir(parents=True, exist_ok=True)

CHUNK_SIZE = 200
CHUNK_OVERLAP = 40


def extract_text(pdf_path):
    pages = []

    with pymupdf.open(pdf_path) as document:
        for page_number, page in enumerate(document, start=1):
            text = page.get_text(sort=True)

            text = " ".join(text.split())

            if text:
                pages.append({
                    "page": page_number,
                    "text": text
                })

    return pages


def chunk_text(text, chunk_size=CHUNK_SIZE,
               overlap=CHUNK_OVERLAP):

    words = text.split()
    chunks = []

    stride = chunk_size - overlap

    for start in range(0, len(words), stride):

        end = start + chunk_size

        chunk = " ".join(words[start:end])

        if chunk:
            chunks.append(chunk)

        if end >= len(words):
            break

    return chunks


def process_papers():

    with open(METADATA_PATH, "r", encoding="utf-8") as file:
        papers = json.load(file)

    all_chunks = []
    processed_papers = 0

    for paper in papers:

        if not paper.get("downloaded"):
            continue

        pdf_path = BASE_DIR / paper["local_path"]

        if not pdf_path.exists():
            continue

        print(f"\nProcessing: {paper['title']}")

        try:
            pages = extract_text(pdf_path)

            chunk_count = 0
            paper_chunks = []

            for page in pages:

                chunks = chunk_text(page["text"])

                for chunk in chunks:

                    chunk_count += 1

                    chunk_data = {
                        "chunk_id": (
                            f"{paper['paper_id']}_{chunk_count}"
                        ),
                        "paper_id": paper["paper_id"],
                        "title": paper["title"],
                        "authors": paper["authors"],
                        "page": page["page"],
                        "text": chunk,
                        "published": paper["published"],
                        "pdf_url": paper["pdf_url"],
                        "doi": paper.get("doi")
                    }

                    paper_chunks.append(chunk_data)

            if paper_chunks:
                all_chunks.extend(paper_chunks)
                processed_papers += 1

            print(f"Pages extracted: {len(pages)}")
            print(f"Chunks created: {chunk_count}")

        except Exception as e:
            print(f"Processing failed: {e}")

    output_path = PROCESSED_DIR / "chunks.json"

    with open(output_path, "w", encoding="utf-8") as file:
        json.dump(
            all_chunks,
            file,
            indent=4,
            ensure_ascii=False
        )

    print("\n" + "=" * 60)
    print("Ingestion completed!")
    print(f"Papers processed: {processed_papers}")
    print(f"Total chunks: {len(all_chunks)}")
    print(f"Chunks saved to: {output_path}")
    print("=" * 60)


if __name__ == "__main__":
    process_papers()
