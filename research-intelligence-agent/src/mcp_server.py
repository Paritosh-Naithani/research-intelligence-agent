import json
import sys
import traceback

from mcp.server.fastmcp import FastMCP

from research_tools import (
    search_arxiv,
    search_recent_arxiv
)


mcp = FastMCP("Research Intelligence Tools")


@mcp.tool()
def find_research_papers(
    query: str,
    max_results: int = 5
) -> str:

    """Search arXiv for relevant research papers."""

    papers = search_arxiv(
        query,
        max_results
    )

    return json.dumps(
        papers,
        ensure_ascii=False
    )


@mcp.tool()
def find_recent_papers(
    query: str,
    max_results: int = 5
) -> str:

    """Search arXiv for recently submitted papers."""

    papers = search_recent_arxiv(
        query,
        max_results
    )

    return json.dumps(
        papers,
        ensure_ascii=False
    )


if __name__ == "__main__":

    try:

        print(
            "Starting Research Intelligence MCP server...",
            file=sys.stderr,
            flush=True
        )

        mcp.run(transport="stdio")

    except Exception:

        traceback.print_exc(file=sys.stderr)

        raise