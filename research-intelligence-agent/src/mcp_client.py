import asyncio
import json
import os
import sys

from pathlib import Path

from mcp import (
    ClientSession,
    StdioServerParameters
)

from mcp.client.stdio import stdio_client


SERVER_PATH = (
    Path(__file__).resolve().parent
    / "mcp_server.py"
)

BASE_DIR = SERVER_PATH.parent.parent


def get_server_parameters():

    if not SERVER_PATH.exists():

        raise FileNotFoundError(
            f"MCP server not found: {SERVER_PATH}"
        )

    environment = os.environ.copy()

    environment["PYTHONUNBUFFERED"] = "1"

    environment["PYTHONIOENCODING"] = "utf-8"

    print("Python executable:", sys.executable)

    print("MCP server:", SERVER_PATH)

    return StdioServerParameters(

        command=sys.executable,

        args=[
            "-u",
            str(SERVER_PATH)
        ],

        cwd=str(BASE_DIR),

        env=environment
    )


async def call_research_tool(
    tool_name,
    query,
    max_results=5
):

    parameters = get_server_parameters()

    async with stdio_client(
        parameters,
        errlog=sys.stderr
    ) as (read, write):

        async with ClientSession(
            read,
            write
        ) as session:

            print("Initializing MCP session...")

            await session.initialize()

            print("MCP session initialized.")

            result = await session.call_tool(

                tool_name,

                arguments={
                    "query": query,
                    "max_results": max_results
                }
            )

            if result.isError:

                raise RuntimeError(
                    str(result.content)
                )

            papers = []

            for item in result.content:

                if not hasattr(item, "text"):
                    continue

                data = json.loads(item.text)

                if isinstance(data, list):

                    papers.extend(data)

                elif isinstance(data, dict):

                    if isinstance(
                        data.get("result"),
                        list
                    ):

                        papers.extend(
                            data["result"]
                        )

                    else:

                        papers.append(data)

            return papers


async def list_research_tools():

    parameters = get_server_parameters()

    async with stdio_client(
        parameters,
        errlog=sys.stderr
    ) as (read, write):

        async with ClientSession(
            read,
            write
        ) as session:

            print("Initializing MCP session...")

            await session.initialize()

            print("MCP session initialized.")

            response = await session.list_tools()

            print("\nAVAILABLE MCP TOOLS")

            for tool in response.tools:

                print("\nTool:", tool.name)

                print(
                    "Description:",
                    tool.description
                )


async def test_mcp():

    await list_research_tools()

    papers = await call_research_tool(

        "find_research_papers",

        'all:"retrieval augmented generation"',

        max_results=3
    )

    print("\nRetrieved papers:", len(papers))

    for paper in papers:

        print("\nTitle:", paper["title"])

        print("Published:", paper["published"])

        print("URL:", paper["url"])


def main():

    asyncio.run(test_mcp())


if __name__ == "__main__":

    main()