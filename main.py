import os
from typing import Literal, cast

import httpx
from markdownify import markdownify
from mcp.server.fastmcp import FastMCP
from tavily import AsyncTavilyClient

SEARXNG_URL = os.getenv("SEARXNG_URL", "http://localhost:8080")
SEARCH_PROVIDER = os.getenv("SEARCH_PROVIDER", "searxng")
TAVILY_API_KEY = os.getenv("TAVILY_API_KEY", "")

mcp = FastMCP(
    "web-search",
    host=os.getenv("FASTMCP_HOST", "127.0.0.1"),
)


@mcp.tool()
async def web_search(query: str, num_results: int = 10) -> str:
    """Search the web and return results.

    Args:
        query: The search query string.
        num_results: Number of results to return (default 10, max 50).
    """
    num_results = min(num_results, 50)

    if SEARCH_PROVIDER == "tavily":
        return await _tavily_search(query, num_results)

    return await _searxng_search(query, num_results)


async def _searxng_search(query: str, num_results: int) -> str:
    """Search using SearXNG."""
    params = {
        "q": query,
        "format": "json",
        "pageno": 1,
    }

    async with httpx.AsyncClient(timeout=15) as client:
        response = await client.get(f"{SEARXNG_URL}/search", params=params)
        response.raise_for_status()
        data = response.json()

    results = data.get("results", [])[:num_results]

    if not results:
        return f"No results found for: {query}"

    lines = [f"Search results for: {query}\n"]
    for i, result in enumerate(results, 1):
        title = result.get("title", "No title")
        url = result.get("url", "")
        content = result.get("content", "No description available")
        lines.append(f"{i}. **{title}**")
        lines.append(f"   URL: {url}")
        lines.append(f"   {content}")
        lines.append("")

    return "\n".join(lines)


async def _tavily_search(query: str, num_results: int) -> str:
    """Search using Tavily."""
    tavily_client = AsyncTavilyClient(api_key=TAVILY_API_KEY)
    # Tavily max_results caps at 20
    tavily_max = min(num_results, 20)
    response = await tavily_client.search(query=query, max_results=tavily_max)

    results = response.get("results", [])

    if not results:
        return f"No results found for: {query}"

    lines = [f"Search results for: {query}\n"]
    for i, result in enumerate(results, 1):
        title = result.get("title", "No title")
        url = result.get("url", "")
        content = result.get("content", "No description available")
        lines.append(f"{i}. **{title}**")
        lines.append(f"   URL: {url}")
        lines.append(f"   {content}")
        lines.append("")

    return "\n".join(lines)


@mcp.tool()
async def fetch_page(url: str) -> str:
    """Fetch the content of a web page and return it as markdown text.

    Args:
        url: The URL of the page to fetch.
    """
    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/120.0.0.0 Safari/537.36"
        )
    }

    async with httpx.AsyncClient(timeout=15, follow_redirects=True) as client:
        response = await client.get(url, headers=headers)
        response.raise_for_status()
        html = response.text

    text = markdownify(html, heading_style="ATX", strip=["script", "style", "img", "a"])

    # Collapse excessive blank lines
    lines = [
        line for line in text.splitlines() if line.strip() or not text.splitlines()
    ]
    cleaned = "\n".join(lines)

    # Truncate if too long (avoid overwhelming context window)
    if len(cleaned) > 20000:
        cleaned = cleaned[:20000] + "\n\n...(truncated)"

    return cleaned


def main():
    transport = cast(
        Literal["stdio", "sse", "streamable-http"],
        os.getenv("MCP_TRANSPORT", "stdio"),
    )
    mcp.run(transport)


if __name__ == "__main__":
    main()
