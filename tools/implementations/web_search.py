"""Web search tool powered by Tavily.

Tavily is a search API built for LLM agents — it returns clean, pre-extracted
content rather than raw HTML, which means the model gets useful text without
us writing a scraper.
"""

import os

from tavily import TavilyClient


def web_search(query: str, max_results: int = 5, **_: object) -> list[dict]:
    # **_ absorbs any extra kwargs a model passes (e.g. "language") that Tavily
    # doesn't need, so the function never crashes on unexpected arguments.
    """Search the web and return a list of result dicts with title, url, content."""
    client = TavilyClient(api_key=os.environ["TAVILY_API_KEY"])
    response = client.search(query=query, max_results=max_results)
    return [
        {
            "title": r["title"],
            "url": r["url"],
            # Tavily returns a pre-extracted text snippet — no HTML parsing needed
            "content": r["content"],
        }
        for r in response["results"]
    ]
