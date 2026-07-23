# Spec 02 — Web Search Tool + Research Specialist

## 1. What this spec covers

Wiring a real web search capability into the agent system so the Research
Specialist can satisfy subtasks that require up-to-date information from the
internet. This is build-order step 1.5 — tools must exist before specialists
can use them.

Two things are built here:
1. **`tools/`** — the tool registry and the `web_search` implementation
2. **`agents/specialists/research.py`** — the Research Specialist's agentic loop

---

## 2. Tool: `web_search`

### Provider choice: Tavily

Use `tavily-python` (the official SDK), not a raw `requests` call.

**Why Tavily over a raw search API:**
Tavily is purpose-built for LLM agents. It returns pre-extracted text content
per result — not raw HTML — which means the model gets useful text without us
writing a scraper or HTML parser. A `requests`-based call to a generic search
API (e.g. SerpAPI, Google Custom Search) would return HTML or structured data
requiring additional processing.

**Why the SDK over raw `requests` to Tavily:**
The SDK handles auth headers, the endpoint URL, request serialisation, and
error responses in one import. No upside to reimplementing that.

### Function signature

```python
def web_search(query: str, max_results: int = 5, **_: object) -> list[dict]:
```

`**_` absorbs any extra kwargs a model passes (e.g. `"language"`) that Tavily
does not accept. This prevents crashes when a model sends unexpected arguments.

### Return shape

```python
[
    {
        "title": str,   # page title
        "url":   str,   # canonical URL
        "content": str, # pre-extracted text snippet from Tavily
    },
    ...
]
```

### Environment variable

```
TAVILY_API_KEY=tvly-...
```

Must be present in `.env`. Add `TAVILY_API_KEY=your-tavily-api-key` to
`.env.example`. Free keys available at https://app.tavily.com.

---

## 3. Tool Registry (`tools/registry.py`)

The registry owns two things:

```
TOOL_REGISTRY: dict[str, callable]   # runtime dispatch: name → function
ALL_TOOLS:     list[dict]            # OpenAI tool schema list passed via tools=
```

### OpenAI tool schema for `web_search`

```json
{
  "type": "function",
  "function": {
    "name": "web_search",
    "description": "Search the web for current information on a topic. Returns a list of results with title, URL, and content snippet. Use this whenever you need up-to-date facts, URLs, pricing, or information that may not be in your training data.",
    "parameters": {
      "type": "object",
      "properties": {
        "query": {
          "type": "string",
          "description": "The search query to look up"
        },
        "max_results": {
          "type": "integer",
          "description": "Number of results to return (default 5, max 10)",
          "default": 5
        }
      },
      "required": ["query"]
    }
  }
}
```

**Rule:** to add a future tool, write the implementation under
`tools/implementations/`, import it in `registry.py`, add it to both
`TOOL_REGISTRY` and `ALL_TOOLS`. Nothing else needs to change.

---

## 4. Research Specialist (`agents/specialists/research.py`)

### Entry point

```python
def run_research_specialist(subtask: Subtask) -> AgentResult:
```

### Provider

OpenAI only (`gpt-4o-mini`). No alternate provider for tool calling.

**Why not Groq:** Groq's current available models (`llama-3.3-70b-versatile`,
`llama-3.1-8b-instant`) do not reliably produce OpenAI-format tool calls in an
agentic loop. `llama-3.3-70b-versatile` generates XML-style function calls
(`<function=web_search ...>`) that Groq's own API rejects. `llama-3.1-8b-instant`
passes simple single-call tests but in a full agentic loop halluccinates the
tool result and the final answer within the same malformed function call —
never actually invoking the real tool. The dedicated Groq tool-use models
(`llama3-groq-*-tool-use-preview`) that were built for this pattern have been
decommissioned as of 2025.

Use Groq for the Supervisor (JSON mode planning, no tool calls). Use OpenAI
for any specialist that requires a real agentic tool loop.

### Agentic loop

```
1. Build messages: [system prompt, user subtask + expected_output_format]
2. Call chat.completions.create(tools=ALL_TOOLS, tool_choice="auto")
3. If finish_reason == "tool_calls":
     a. Append assistant message to history
     b. For each tool call in message.tool_calls:
          - Parse arguments from JSON
          - Dispatch via TOOL_REGISTRY[name](**args)
          - Record ToolCall (inputs, output, latency_ms, success, error)
          - Append {"role": "tool", "tool_call_id": tc.id, "content": result_json}
     c. Loop back to step 2
4. If finish_reason == "stop": break
5. Return AgentResult with output, tool_calls, reasoning, confidence
```

**Loop cap:** `MAX_ITERATIONS = 5`. A well-scoped research subtask should not
need more than 5 search rounds. The cap also prevents runaway loops when tools
repeatedly fail (e.g. missing API key causes the model to retry indefinitely).

### How tool calling works (the three steps)

**Step 1 — model signals it wants a tool**

The model responds with `finish_reason="tool_calls"` instead of `"stop"`.
The assistant message contains a `tool_calls` list:

```python
message.tool_calls = [
    ChatCompletionMessageToolCall(
        id="call_abc123",
        type="function",
        function=Function(
            name="web_search",
            arguments='{"query": "top CRM tools 2024", "max_results": 5}'
        )
    )
]
```

**Step 2 — code extracts arguments and dispatches**

```python
args = json.loads(tc.function.arguments)
result = TOOL_REGISTRY[tc.function.name](**args)
```

`TOOL_REGISTRY` is a plain dict. The `name` in the tool schema must exactly
match the key in the registry.

**Step 3 — result fed back as a `tool` role message**

```python
messages.append({
    "role": "tool",
    "tool_call_id": tc.id,      # links result to the specific call
    "content": json.dumps(result),
})
```

The model reads this on the next turn and knows: *"my web_search returned
these results, now I can synthesise an answer."* The `tool_call_id` is the
pairing key — the model uses it to associate each result with the call that
produced it.

### Observed model behaviour

When given "find the top 3 CRM tools and their official websites", `gpt-4o-mini`
made 4 calls:

| # | Query | Why |
|---|---|---|
| 1 | `"top CRM tools 2023"` | Broad sweep to decide which 3 tools to recommend |
| 2 | `"Salesforce official website"` | Verify exact URL before citing |
| 3 | `"HubSpot official website"` | Same — did not trust training data for the URL |
| 4 | `"Zoho CRM official website"` | Same |

The model was appropriately cautious — used one search to decide *what* to
recommend, then three targeted searches to verify *exact URLs* rather than
guessing from training data.

---

## 5. Dependency

Add to `pyproject.toml`:

```toml
"tavily-python>=0.5.0",
```

Install: `uv add tavily-python`

---

## 6. Smoke test (`scripts/test_specialist.py`)

```bash
uv run python scripts/test_specialist.py
# or with a custom subtask:
uv run python scripts/test_specialist.py "find the top 5 open source databases"
```

Default subtask: `"find the top 3 CRM tools and their official websites"`

Output shows: `subtask_id`, `specialist`, `confidence`, `reasoning`,
each tool call with inputs/latency/success/first result, and the final output.

---

## 7. Files changed

| File | Change |
|---|---|
| `tools/implementations/web_search.py` | New — Tavily search implementation |
| `tools/registry.py` | New — tool schema + dispatch map |
| `agents/specialists/research.py` | New — agentic loop, OpenAI tool calling |
| `scripts/test_specialist.py` | New — CLI smoke test |
| `pyproject.toml` | Added `tavily-python>=0.5.0` |
| `.env.example` | Added `TAVILY_API_KEY` placeholder |

---

## 8. Known limitations

- **Groq not supported for tool calling.** See section 4 for the full
  explanation. This is a model capability gap, not a code issue. Revisit when
  Groq releases a stable tool-use model.
- **Tavily free tier.** The dev key has rate limits. For sustained load, use a
  paid Tavily key or implement request throttling.
- **`confidence` is static (0.8).** The Research Specialist always returns 0.8.
  Real confidence scoring is the Reviewer's job (spec 03).
- **No retry on tool failure.** If a tool call errors, the error string is fed
  back to the model and it may retry with a different query, but there is no
  explicit retry logic in the loop. Add if needed once the Reviewer is in place.
