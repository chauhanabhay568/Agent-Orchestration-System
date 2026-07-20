"""Core entities of the system, as defined in DESIGN.md section 3.

Agents are just functions that read and transform this state.
"""

from pydantic import BaseModel
from enum import Enum
from datetime import datetime
from typing import Any


class SpecialistType(str, Enum):
    RESEARCH = "research"
    DATA_ANALYSIS = "data_analysis"
    WRITING = "writing"
    CODE_EXECUTION = "code_execution"


class SubtaskStatus(str, Enum):
    PENDING = "pending"
    RUNNING = "running"
    NEEDS_REVIEW = "needs_review"
    NEEDS_HUMAN = "needs_human"
    DONE = "done"
    FAILED = "failed"


class Subtask(BaseModel):
    id: str
    description: str
    assigned_specialist: SpecialistType
    required_inputs: list[str]          # ids of subtasks this depends on
    expected_output_format: str
    estimated_complexity: int           # 1-5, supervisor's own estimate
    status: SubtaskStatus = SubtaskStatus.PENDING
    attempt_count: int = 0


class ExecutionPlan(BaseModel):
    task_id: str
    subtasks: list[Subtask]
    created_at: datetime
    confidence: float                   # 0-1, supervisor's confidence in this plan
    reasoning: str                      # why this decomposition


class ToolCall(BaseModel):
    tool_name: str
    inputs: dict[str, Any]
    output: Any | None = None
    latency_ms: int | None = None
    success: bool | None = None
    error: str | None = None


class AgentResult(BaseModel):
    subtask_id: str
    specialist: SpecialistType
    output: Any
    tool_calls: list[ToolCall]
    reasoning: str
    confidence: float


class ReviewDecision(BaseModel):
    subtask_id: str
    verdict: str                        # "approve" | "reject" | "escalate"
    quality_score: float
    feedback: str | None = None


class EscalationLevel(str, Enum):
    NOTIFY = "notify"                   # proceed, just inform
    APPROVE_ACTION = "approve_action"   # human confirms next step
    APPROVE_PLAN = "approve_plan"       # human reviews full plan pre-execution
    TAKE_OVER = "take_over"             # human provides output directly


class Escalation(BaseModel):
    id: str
    task_id: str
    subtask_id: str | None
    level: EscalationLevel
    reason: str                         # which trigger fired
    context: dict[str, Any]             # everything the human needs to decide
    resolution: str | None = None
    resolved_at: datetime | None = None


class MemoryEntry(BaseModel):
    id: str
    task_summary: str
    approach_used: str
    worked: bool
    tools_used: list[str]
    user_preferences_observed: list[str]
    embedding: list[float] | None = None
    importance_score: float = 0.5
    created_at: datetime
    last_accessed_at: datetime | None = None


class Task(BaseModel):
    id: str
    user_request: str
    plan: ExecutionPlan | None = None
    results: list[AgentResult] = []
    escalations: list[Escalation] = []
    status: str = "pending"
    created_at: datetime
