import arxiv


def search_arxiv(query: str, max_results: int = 5):

    max_results = max(1, min(max_results, 10))

    client = arxiv.Client(
        page_size=10,
        delay_seconds=3,
        num_retries=3
    )

    search = arxiv.Search(
        query=query,
        max_results=max_results,
        sort_by=arxiv.SortCriterion.Relevance
    )

    papers = []

    for paper in client.results(search):

        papers.append({
            "paper_id": paper.get_short_id(),
            "title": paper.title,
            "authors": [
                author.name
                for author in paper.authors
            ],
            "abstract": paper.summary,
            "published": paper.published.isoformat(),
            "pdf_url": paper.pdf_url,
            "url": paper.entry_id,
            "categories": paper.categories
        })

    return papers


def search_recent_arxiv(
    query: str,
    max_results: int = 5
):

    max_results = max(1, min(max_results, 10))

    client = arxiv.Client(
        page_size=10,
        delay_seconds=3,
        num_retries=3
    )

    search = arxiv.Search(
        query=query,
        max_results=max_results,
        sort_by=arxiv.SortCriterion.SubmittedDate,
        sort_order=arxiv.SortOrder.Descending
    )

    papers = []

    for paper in client.results(search):

        papers.append({
            "paper_id": paper.get_short_id(),
            "title": paper.title,
            "authors": [
                author.name
                for author in paper.authors
            ],
            "abstract": paper.summary,
            "published": paper.published.isoformat(),
            "pdf_url": paper.pdf_url,
            "url": paper.entry_id,
            "categories": paper.categories
        })

    return papers


def main():

    papers = search_arxiv(
        'all:"retrieval augmented generation"',
        max_results=3
    )

    for paper in papers:

        print("\n" + "=" * 60)

        print("Title:", paper["title"])

        print("Published:", paper["published"])

        print("Authors:", paper["authors"])

        print("Abstract:", paper["abstract"][:500])

        print("URL:", paper["url"])


if __name__ == "__main__":

    main()