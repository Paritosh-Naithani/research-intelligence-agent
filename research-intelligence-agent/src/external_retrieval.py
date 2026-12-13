import asyncio
import re
import traceback

from mcp_client import call_research_tool


def extract_search_query(question):

    cleaned = question.strip()

    patterns = [
        r"\bfind\b",
        r"\bsearch\b",
        r"\bshow me\b",
        r"\bthe latest\b",
        r"\blatest\b",
        r"\brecent\b",
        r"\bnew\b",
        r"\bresearch papers\b",
        r"\bpapers\b",
        r"\bresearch\b",
        r"\babout\b",
        r"\bon arxiv\b"
    ]

    for pattern in patterns:

        cleaned = re.sub(
            pattern,
            "",
            cleaned,
            flags=re.IGNORECASE
        )

    cleaned = re.sub(
        r"[^a-zA-Z0-9 \-]",
        " ",
        cleaned
    )

    cleaned = " ".join(cleaned.split())

    if not cleaned:
        cleaned = "artificial intelligence"

    return f'all:"{cleaned}"'


def retrieve_external(question, top_k=5):

    search_query = extract_search_query(question)

    print("External search query:", search_query)

    recent = bool(
        re.search(
            r"\b(latest|recent|new)\b",
            question,
            re.IGNORECASE
        )
    )

    tool_name = (
        "find_recent_papers"
        if recent
        else "find_research_papers"
    )

    print("Selected MCP tool:", tool_name)

    try:

        papers = asyncio.run(
            call_research_tool(
                tool_name,
                search_query,
                max_results=top_k
            )
        )

    except Exception:

        print("\nMCP retrieval failed.")
        print("Complete error traceback:\n")

        traceback.print_exc()

        raise

    print(f"Retrieved {len(papers)} external papers.")

    sources = []

    for paper in papers:

        sources.append({

            "chunk_id": (
                "external_" + paper["paper_id"]
            ),

            "paper_id": paper["paper_id"],

            "title": paper["title"],

            "authors": paper["authors"],

            "published": paper["published"],

            "page": "Abstract",

            "text": (
                f"Published: {paper['published']}\n"
                f"Abstract: {paper['abstract']}"
            ),

            "pdf_url": paper["pdf_url"],

            "retrieval_method": "external_mcp",

            "candidate_origin": "external_mcp"
        })

    return sources


def main():

    print("=" * 60)
    print("EXTERNAL RESEARCH RETRIEVAL")
    print("=" * 60)

    while True:

        question = input(
            "\nResearch question: "
        ).strip()

        if question.lower() in ["exit", "quit"]:
            break

        if not question:
            continue

        try:

            results = retrieve_external(
                question,
                top_k=5
            )

            if not results:
                print("No research papers found.")
                continue

            for index, source in enumerate(
                results,
                start=1
            ):

                print("\n" + "=" * 60)

                print("Rank:", index)

                print("Title:", source["title"])

                print("Authors:", source["authors"])

                print("Published:", source["published"])

                print("Abstract:", source["text"])

                print("URL:", source["pdf_url"])

        except Exception as error:

            print("\nExternal retrieval failed:", error)


if __name__ == "__main__":

    main()