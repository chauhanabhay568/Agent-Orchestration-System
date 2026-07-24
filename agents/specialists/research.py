"""Research specialist: satisfies a Subtask by searching the web.

The specialist runs an agentic loop:
  1. Send subtask + tools to the model
  2. If model requests tool calls → execute them, feed results back, repeat
  3. When model stops requesting tools → return its final text as AgentResult

Uses OpenAI gpt-4o-mini via the chat.completions API.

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
from datetime import datetime, timezone

from dotenv import load_dotenv
from openai import OpenAI

from models.entities import AgentResult, SpecialistType, Subtask, ToolCall
from tools.registry import ALL_TOOLS, TOOL_REGISTRY

load_dotenv()

OPENAI_MODEL = "gpt-4o-mini"

SYSTEM_PROMPT = """\
You are the Research Specialist in a multi-agent system. Your job is to gather
accurate, up-to-date information from the web to fully satisfy a given subtask.

Use the web_search tool as many times as needed. Once you have enough information,
synthesize it into a clear, well-structured answer that matches the expected output
format described in the subtask. Do not pad with filler — only include what is needed.
"""

MAX_ITERATIONS = 5


def _run_loop(
    client: OpenAI,
    model: str,
    subtask: Subtask,
    system_prompt: str = SYSTEM_PROMPT,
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

            if result is not None:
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
    client = OpenAI()
    return _run_loop(client, OPENAI_MODEL, subtask)
