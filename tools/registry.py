"""Tool registry: one place that owns every tool definition and its callable.

Two things live here:
1. TOOL_REGISTRY — maps tool name → Python function (used at runtime to dispatch calls)
2. ALL_TOOLS     — OpenAI-format JSON schema list (passed to the model via `tools=`)

To add a new tool: write the implementation, import it here, add it to both dicts/lists.
"""

from tools.implementations.web_search import web_search

# OpenAI function-calling schema for web_search.
# This JSON tells the model what the tool does and what arguments it takes.
# The model reads this and decides on its own when and how to call it.
WEB_SEARCH_TOOL = {
    "type": "function",
    "function": {
        "name": "web_search",
        "description": (
            "Search the web for current information on a topic. "
            "Returns a list of results with title, URL, and content snippet. "
            "Use this whenever you need up-to-date facts, URLs, pricing, or "
            "information that may not be in your training data."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                    "description": "The search query to look up",
                },
                "max_results": {
                    "type": "integer",
                    "description": "Number of results to return (default 5, max 10)",
                    "default": 5,
                },
            },
            "required": ["query"],
        },
    },
}

# Runtime dispatch map: tool name → callable.
# When the model says "call web_search", we look it up here and invoke it.
#TOOL_REGISTRY is a dictionary whose "keys" are string and "values" are callabale(a function)
TOOL_REGISTRY: dict[str, callable] = {
    "web_search": web_search,
}

# Full list of tool schemas to pass to the model via `tools=`.
ALL_TOOLS: list[dict] = [WEB_SEARCH_TOOL]
