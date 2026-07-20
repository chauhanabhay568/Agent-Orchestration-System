"""Supervisor agent: decomposes a user request into an ExecutionPlan.

DESIGN.md section 4 — the planner node. This is build-order step 1 scope:
planning only, no memory retrieval yet.

Provider support:
- "groq"  — uses Groq's OpenAI-compatible API (chat.completions + JSON mode)
- "openai" — uses OpenAI's responses.parse() API (default)
Set PLANNING_PROVIDER env var to switch; defaults to "groq" when GROQ_API_KEY is set.
"""

"""
        User Request
              │
              ▼
        make_plan()
              │
              ▼
        Choose Provider
        (OpenAI / Groq)
              │
              ▼
        Send SYSTEM_PROMPT + User Request
              │
              ▼
        LLM creates JSON Plan
              │
              ▼
        Pydantic validates JSON
              │
              ▼
        ExecutionPlan created
              │
              ▼
        Return ExecutionPlan
"""

import json
import os
import uuid
from datetime import datetime, timezone

from dotenv import load_dotenv
from openai import OpenAI
from pydantic import BaseModel

from models.entities import ExecutionPlan, Subtask

load_dotenv()

GROQ_BASE_URL = "https://api.groq.com/openai/v1"
GROQ_MODEL = "llama-3.3-70b-versatile"
OPENAI_MODEL = "gpt-4o-mini"

SYSTEM_PROMPT = """\
You are the Supervisor of a multi-agent system. Decompose the user's request into
subtasks and assign each to one specialist: research, data_analysis, writing, or
code_execution.

Rules:
- Give each subtask a short unique id (e.g. "s1", "s2").
- required_inputs lists the ids of subtasks whose outputs this subtask needs;
  use [] for subtasks with no dependencies. Never reference an id that does not
  exist in the plan, and never create dependency cycles.
- expected_output_format concretely describes what the subtask must produce
  (e.g. "markdown table with one row per tool").
- estimated_complexity is your own estimate from 1 (trivial) to 5 (very hard).
- Every subtask starts with status "pending" and attempt_count 0.
- confidence is your honest 0-1 confidence that executing this plan will satisfy
  the request. reasoning explains why you decomposed it this way.
- Prefer the smallest plan that covers the request; do not pad with filler subtasks.

Respond with a JSON object matching this exact schema:
{
  "subtasks": [
    {
      "id": "s1",
      "description": "...",
      "assigned_specialist": "research" | "data_analysis" | "writing" | "code_execution",
      "required_inputs": [],
      "expected_output_format": "...",
      "estimated_complexity": 1-5,
      "status": "pending",
      "attempt_count": 0
    }
  ],
  "confidence": 0.0-1.0,
  "reasoning": "..."
}
"""


class _PlanDraft(BaseModel):
    """What the LLM is asked to produce. task_id and created_at are the
    program's job, not the model's, so they are absent here and filled in
    by make_plan."""

    subtasks: list[Subtask]
    confidence: float
    reasoning: str


def _make_plan_groq(user_request: str) -> ExecutionPlan:
    """Plan using Groq via the OpenAI-compatible chat.completions endpoint."""
    client = OpenAI(
        api_key=os.environ["GROQ_API_KEY"],
        base_url=GROQ_BASE_URL,
    )
  # Build the completion request with the supervisor prompt and the user's
  # request. JSON mode keeps the response machine-parseable for validation.
    response = client.chat.completions.create(
        model=GROQ_MODEL,
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_request},
        ],
        response_format={"type": "json_object"},
        temperature=0.2,
    )
  # Validate the model output against the draft schema, then construct the
  # final ExecutionPlan with runtime-generated metadata.
    raw = response.choices[0].message.content
    draft = _PlanDraft.model_validate(json.loads(raw))
    return ExecutionPlan(
        task_id=str(uuid.uuid4()),
        subtasks=draft.subtasks,
        created_at=datetime.now(timezone.utc),
        confidence=draft.confidence,
        reasoning=draft.reasoning,
    )


def _make_plan_openai(user_request: str) -> ExecutionPlan:
    """Plan using OpenAI's responses.parse() API."""
    client = OpenAI()
    response = client.responses.parse(
        model=OPENAI_MODEL,
        instructions=SYSTEM_PROMPT,
        input=user_request,
        text_format=_PlanDraft,
    )
    draft = response.output_parsed
    return ExecutionPlan(
        task_id=str(uuid.uuid4()),
        subtasks=draft.subtasks,
        created_at=datetime.now(timezone.utc),
        confidence=draft.confidence,
        reasoning=draft.reasoning,
    )


def make_plan(user_request: str) -> ExecutionPlan:
    provider = os.getenv("PLANNING_PROVIDER", "groq" if os.getenv("GROQ_API_KEY") else "openai")
    if provider == "groq":
        return _make_plan_groq(user_request)
    return _make_plan_openai(user_request)
