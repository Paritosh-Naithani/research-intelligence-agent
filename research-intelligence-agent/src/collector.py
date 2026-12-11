
import arxiv
import json
import requests
import time
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent

PAPERS_DIR = BASE_DIR / "data" / "papers"
METADATA_DIR = BASE_DIR / "data" / "metadata"

PAPERS_DIR.mkdir(parents=True, exist_ok=True)
METADATA_DIR.mkdir(parents=True, exist_ok=True)

client = arxiv.Client(
    page_size=20,
    delay_seconds=3,
    num_retries=3
)

QUERIES = [
    "cat:cs.CL AND all:transformer",
    'cat:cs.LG AND all:"deep learning"',
    'cat:cs.AI AND all:"large language models"',
    'cat:cs.CL AND all:"retrieval augmented generation"'
]


def collect_papers():
    papers = []
    seen_ids = set()

    for query in QUERIES:
        print(f"\nSearching: {query}")

        search = arxiv.Search(
            query=query,
            max_results=5,
            sort_by=arxiv.SortCriterion.Relevance
        )

        for paper in client.results(search):

            paper_id = paper.get_short_id()

            if paper_id in seen_ids:
                continue

            seen_ids.add(paper_id)

            filename = paper_id.replace("/", "_") + ".pdf"
            pdf_path = PAPERS_DIR / filename

            metadata = {
                "paper_id": paper_id,
                "title": paper.title,
                "authors": [
                    author.name for author in paper.authors
                ],
                "abstract": paper.summary,
                "published": paper.published.isoformat(),
                "categories": paper.categories,
                "pdf_url": paper.pdf_url,
                "doi": paper.doi,
                "local_path": str(
                    pdf_path.relative_to(BASE_DIR)
                )
            }

            try:
                if not pdf_path.exists():
                    response = requests.get(
                        paper.pdf_url,
                        timeout=60
                    )

                    response.raise_for_status()

                    if not response.content.startswith(b"%PDF-"):
                        raise ValueError("Response is not a valid PDF")

                    pdf_path.write_bytes(response.content)

                    print(f"Downloaded: {paper.title}")

                    time.sleep(3)

                else:
                    print(f"Already exists: {paper.title}")

                metadata["downloaded"] = True

            except Exception as e:
                print(f"Download failed: {e}")
                metadata["downloaded"] = False

            papers.append(metadata)

    output_path = METADATA_DIR / "papers.json"

    with open(output_path, "w", encoding="utf-8") as file:
        json.dump(papers, file, indent=4, ensure_ascii=False)

    successful = sum(
        1 for paper in papers if paper["downloaded"]
    )

    print("\n" + "=" * 60)
    print("Collection completed!")
    print(f"Total unique papers: {len(papers)}")
    print(f"Successful downloads: {successful}")
    print(f"Failed downloads: {len(papers) - successful}")
    print(f"Metadata saved to: {output_path}")
    print("=" * 60)


if __name__ == "__main__":
    collect_papers()
