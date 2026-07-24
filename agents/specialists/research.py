"""Research specialist: satisfies a Subtask by searching the web.

The specialist runs an agentic loop:
  1. Send subtask + tools to the model
  2. If model requests tool calls → execute them, feed results back, repeat
  3. When model stops requesting tools → return its final text as AgentResult

Provider support (mirrors supervisor.py):
- "groq"   — llama-3.3-70b-versatile via Groq's OpenAI-compatible API
- "openai" — gpt-4o-mini via OpenAI
Set RESEARCH_PROVIDER env var to switch; defaults to "groq" when GROQ_API_KEY is set.

The architecture(This is the flow you should remember):

Supervisor
      │
      ▼
Research Specialist
      │
      ▼
Receive Subtask
      │
      ▼
LLM reads Subtask
      │
      ▼
Does it need web search?
      │
      ├─────────────── No
      │                 │
      │                 ▼
      │             Final Answer
      │
      ▼
     Yes
      │
      ▼
Call web_search Tool
      │
      ▼
Python executes Tool
      │
      ▼
Search Results
      │
      ▼
Give Results back to LLM
      │
      ▼
Need another search?
      │
      ├──── Yes ───► Repeat
      │
      ▼
      No
      │
      ▼
Return AgentResult
"""

import json
import os
from datetime import datetime, timezone

from dotenv import load_dotenv
from openai import OpenAI

from models.entities import AgentResult, SpecialistType, Subtask, ToolCall
from tools.registry import ALL_TOOLS, TOOL_REGISTRY

load_dotenv()

GROQ_BASE_URL = "https://api.groq.com/openai/v1"
# llama-3.1-8b-instant is the only currently available Groq model that correctly
# produces OpenAI-format tool calls. llama-3.3-70b-versatile generates XML-style
# function calls (<function=...>) that Groq's own API rejects with tool_use_failed.
GROQ_MODEL = "llama-3.1-8b-instant"
OPENAI_MODEL = "gpt-4o-mini"

SYSTEM_PROMPT = """\
You are the Research Specialist in a multi-agent system. Your job is to gather
accurate, up-to-date information from the web to fully satisfy a given subtask.

Use the web_search tool as many times as needed. Once you have enough information,
synthesize it into a clear, well-structured answer that matches the expected output
format described in the subtask. Do not pad with filler — only include what is needed.
"""

# Groq's llama-3.1-8b-instant tries to batch multiple tool calls in XML format
# when told it can call tools "as many times as needed". This simpler prompt
# keeps it to one call per turn, which maps to proper OpenAI-format tool calls.
SYSTEM_PROMPT_GROQ = """\
You are a research agent. Use the web_search tool to look up information, one search at a time.
After getting results, synthesize them into a clear answer matching the requested output format.
"""

MAX_ITERATIONS = 5


def _run_loop(
    client: OpenAI,
    model: str,
    subtask: Subtask,
    system_prompt: str = SYSTEM_PROMPT,
    # Groq free tier has tight TPM limits; truncating result content keeps us
    # within budget. None = no truncation (used for OpenAI).
    content_truncate: int | None = None,
) -> AgentResult:
    """Shared agentic loop — works with any OpenAI-compatible client."""
    messages: list[dict] = [
        {"role": "system", "content": system_prompt},
        {
            "role": "user",
            "content": (
                f"Subtask: {subtask.description}\n"
                f"Expected output format: {subtask.expected_output_format}"
            ),
        },
    ]

    tool_calls_made: list[ToolCall] = []

    # Keep calling until the model stops requesting tools or we hit the cap.
    # The cap prevents runaway loops when tools keep failing.
    for _ in range(MAX_ITERATIONS):
        response = client.chat.completions.create(
            model=model,
            messages=messages,
            tools=ALL_TOOLS,
            # "auto" — model decides when to call tools vs. answer directly
            tool_choice="auto",
        )

        message = response.choices[0].message
        finish_reason = response.choices[0].finish_reason

        # Model finished — no more tool calls
        if finish_reason != "tool_calls":
            break

        # Append the assistant's tool-call request so it stays in context
        messages.append(message)

        # Execute every tool the model requested this turn
        for tc in message.tool_calls:
            args = json.loads(tc.function.arguments)
            start = datetime.now(timezone.utc)

            try:
                result = TOOL_REGISTRY[tc.function.name](**args)
                success = True
                error = None
            except Exception as e:
                result = None
                success = False
                error = str(e)

            latency_ms = int(
                (datetime.now(timezone.utc) - start).total_seconds() * 1000
            )

            tool_calls_made.append(ToolCall(
                tool_name=tc.function.name,
                inputs=args,
                output=result,
                latency_ms=latency_ms,
                success=success,
                error=error,
            ))

            # Feed result back as a "tool" role message so the model can read it.
            # Truncate content field when needed to stay within model token limits.
            if result is not None and content_truncate is not None:
                trimmed = [
                    {**r, "content": r["content"][:content_truncate]} for r in result
                ]
                tool_content = json.dumps(trimmed)
            elif result is not None:
                tool_content = json.dumps(result)
            else:
                tool_content = f"Error: {error}"

            messages.append({
                "role": "tool",
                "tool_call_id": tc.id,  # pairs this result to the specific call
                "content": tool_content,
            })

    return AgentResult(
        subtask_id=subtask.id,
        specialist=SpecialistType.RESEARCH,
        output=message.content or "",
        tool_calls=tool_calls_made,
        reasoning=f"Completed {len(tool_calls_made)} web search(es) to satisfy: {subtask.description}",
        # Static for now — the Reviewer will assess quality independently
        confidence=0.8,
    )


def run_research_specialist(subtask: Subtask) -> AgentResult:
    provider = os.getenv("RESEARCH_PROVIDER", "groq" if os.getenv("GROQ_API_KEY") else "openai")

    if provider == "groq":
        client = OpenAI(
            api_key=os.environ["GROQ_API_KEY"],
            base_url=GROQ_BASE_URL,
        )
        return _run_loop(client, GROQ_MODEL, subtask, system_prompt=SYSTEM_PROMPT_GROQ, content_truncate=300)

    client = OpenAI()
    return _run_loop(client, OPENAI_MODEL, subtask)
