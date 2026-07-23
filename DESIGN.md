# Agent Orchestration System — Design Doc (v0.1)

## 1. What is this?

A multi-agent system where a **Supervisor** agent breaks a complex task into subtasks,
delegates them to **Specialist** agents that use tools, has a **Reviewer** check the
work, escalates to a **human** when confidence is low or the action is sensitive, and
remembers what worked across tasks so future planning gets better.

**Success looks like:** I give it a non-trivial research/analysis task, it plans,
delegates, executes with real tools, catches its own mistakes via review, pulls in a
human for one sensitive step, and I can open a trace and see exactly why it did what
it did.

## 2. Goals / Non-Goals (v1)

**Goals**
- Reliable task decomposition → delegation → execution → review loop
- At least 2 working specialist agents with real tools (not mocked)
- Working memory (per-task) + long-term memory (cross-task) that measurably
  changes planning behavior
- Human-in-the-loop with at least 2 approval levels wired to real triggers
- A trace you can open after the fact and understand what happened and why

**Explicit Non-Goals (v1)**
- Not building a general-purpose agent framework — this is one opinionated pipeline
- No auth/multi-tenant support — single user, local/dev use
- No fine-tuning or custom models — off-the-shelf LLM APIs only
- Memory consolidation/decay (Phase 2.4) — nice to have, cut if it threatens quality
  elsewhere
- Fancy React review UI — Streamlit is fine, functionality > polish here
- Distributed/multi-node execution — single machine, Celery is for async, not scale

Write down anything you cut later here too, so future-you knows it was a decision,
not an oversight.

## 3. Core Entities

These are the nouns of the system. Get these right before writing any agent logic —
agents are just functions that read and transform this state.

```python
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
```

This is a starting point, not gospel — you'll adjust fields once you're actually
writing the supervisor's planning prompt and realize you need one more field. That's
fine. Update this doc when you do, so it stays the source of truth.

## 4. Architecture

```
User Request
     │
     ▼
┌─────────────┐      queries       ┌──────────────────┐
│  Supervisor  │◄──────────────────│  Long-term Memory│
│   (planner)  │                   │    (ChromaDB)    │
└──────┬───────┘                   └──────────────────┘
       │ ExecutionPlan
       ▼
┌─────────────────────────────────────────┐
│         Working Memory (Redis)          │
│  plan, completed outputs, error logs    │
└──────┬──────────────────────────────────┘
       │
       ▼
┌──────────────┐   fails 2x / sensitive   ┌──────────────┐
│  Specialist  │─────────────────────────►│ Human Review │
│    Agent     │                          │    Queue     │
└──────┬───────┘                          └──────┬───────┘
       │ AgentResult                             │ resolution
       ▼                                         │
┌──────────────┐  low quality score              │
│   Reviewer    │──────────────────────────────────►│
└──────┬────────┘                                   │
       │ approve                                    │
       ▼                                            │
┌──────────────┐  ◄─────────────────────────────────┘
│  Synthesis   │
└──────┬───────┘
       │
       ▼
  Final Output ──► write lesson learned ──► Long-term Memory
```

Every arrow above is a LangGraph edge. Draw this on paper/Excalidraw yourself before
coding the graph — if you can't draw it, you don't understand it well enough to wire
it up in LangGraph yet.

## 5. State Machine — Conditional Edges

This is the part that's easy to underestimate. Write out every conditional edge in
plain English before touching code:

| From | Condition | To |
|---|---|---|
| Planning | confidence < threshold | Human (approve_plan) |
| Planning | confidence >= threshold | Specialist execution |
| Specialist | tool call fails, attempt < 2 | Retry (same specialist) |
| Specialist | tool call fails, attempt >= 2 | Human (approve_action) |
| Specialist | subtask involves sensitive op | Human (approve_action), before execution |
| Specialist done | — | Reviewer |
| Reviewer | quality_score >= threshold | Synthesis / next subtask |
| Reviewer | quality_score < threshold | Back to Specialist, with feedback |
| Reviewer | verdict == escalate | Human (approve_action) |
| Human | approved | Resume from paused step |
| Human | rejected | Back to Planning (replan) |
| Human | take_over | Use human output directly, skip agent |

Fill this table in fully before Phase 1.4 — it's your actual LangGraph spec.

## 6. Tech Stack Decisions

| Layer | Choice | Why |
|---|---|---|
| Orchestration | LangGraph | explicit state machine, conditional edges, checkpointing |
| Working memory | Redis | fast, ephemeral, scoped to one task |
| Long-term memory | ChromaDB | semantic retrieval across past tasks |
| Persistent state | Postgres | tasks, plans, escalations, audit trail |
| Async execution | Celery + Redis | specialists can run in parallel |
| Review UI | Streamlit | you already know it from the RAG project — don't context-switch |
| Tracing | structured JSON spans → Postgres, simple tree view | OTel is nice but optional; cut if it threatens the rest |
| Package mgmt | uv, Python 3.11 | your standard setup |
| LLM provider | Groq (default) + OpenAI (fallback) | Groq runs llama-3.3-70b-versatile via OpenAI-compatible API; switch with `PLANNING_PROVIDER` env var. Groq is default when `GROQ_API_KEY` is set — faster and free-tier friendly for dev. OpenAI (`gpt-4o-mini`) available as fallback via `PLANNING_PROVIDER=openai` |

## 7. Repo Structure

```
agent-orchestrator/
├── DESIGN.md
├── pyproject.toml
├── docker-compose.yml
├── models/
│   └── entities.py            # section 3 entities (single source of truth)
├── scripts/
│   └── test_planning.py       # manual CLI smoke test for planning
├── agents/
│   ├── supervisor.py
│   ├── specialists/
│   │   ├── research.py
│   │   ├── data_analysis.py
│   │   ├── writing.py
│   │   └── code_execution.py
│   └── reviewer.py
├── graph/
│   └── build_graph.py        # LangGraph wiring, all conditional edges
├── memory/
│   ├── working.py             # Redis
│   └── longterm.py            # ChromaDB
├── tools/
│   ├── registry.py
│   └── implementations/
├── escalation/
│   ├── triggers.py
│   └── queue.py
├── tracing/
│   └── spans.py
├── api/
│   └── main.py                 # FastAPI, task submission + status
├── ui/
│   ├── review_app.py            # Streamlit human review
│   └── trace_app.py             # Streamlit trace explorer
└── tests/
    ├── test_planning.py
    ├── test_specialists.py
    ├── test_reviewer.py
    ├── test_escalation.py
    └── test_memory_retrieval.py
```

## 8. Build Order (Walking Skeleton First)

Don't build phase-by-phase from the original doc top to bottom with full depth each
time. Instead:

1. **Skeleton**: one task → supervisor makes a trivial 1-subtask plan → one
   specialist runs one real tool → output returned. No memory, no review, no human
   loop, no tracing. Ugly, but proves the plumbing works.
2. **Multi-subtask + dependencies**: plan with 2-3 subtasks, some depending on
   others. Prove sequencing works.
3. **Reviewer loop**: add reviewer, prove reject → retry-with-feedback works.
4. **Working memory**: Redis-backed shared state across subtasks in one task.
5. **Long-term memory**: ChromaDB, retrieval injected into planning prompt. Test
   that a second similar task actually plans differently because of memory.
6. **Human-in-the-loop**: wire real triggers, build the approval queue + Streamlit
   review UI.
7. **Tracing**: structured spans, simple tree view.
8. **Polish**: demo scenario, docker-compose, tests you haven't already written
   inline, README + narrative.

Test after each numbered step, not just at the end.

## 9. Open Questions (fill in as you learn)

- What's the actual confidence threshold for auto-escalation? (start with a guess,
  tune once you see real plans)
- How much conversation history goes into the planning prompt vs. retrieved memory?
- What counts as a "sensitive operation" for this v1? (be concrete — e.g. any tool
  call tagged `destructive=True` in the registry)
- Cost ceiling per task before something should halt and ask?

---
*Update this doc as decisions change. It should always reflect what the system
actually does, not what you originally planned.*