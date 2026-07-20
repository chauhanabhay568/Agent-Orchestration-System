"""Supervisor agent: decomposes a user request into an ExecutionPlan.

DESIGN.md section 4 — the planner node. This is build-order step 1 scope:
planning only, no memory retrieval yet.
"""

import uuid
from datetime import datetime, timezone

from dotenv import load_dotenv
from openai import OpenAI
from pydantic import BaseModel

from models.entities import ExecutionPlan, Subtask

load_dotenv()

PLANNING_MODEL = "gpt-5-mini"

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
"""


class _PlanDraft(BaseModel):
    """What the LLM is asked to produce. task_id and created_at are the
    program's job, not the model's, so they are absent here and filled in
    by make_plan."""

    subtasks: list[Subtask]
    confidence: float
    reasoning: str


def make_plan(user_request: str) -> ExecutionPlan:
    client = OpenAI()
    response = client.responses.parse(
        model=PLANNING_MODEL,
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
