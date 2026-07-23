<!--
SYNC IMPACT REPORT
==================
Version change: (none) → 1.0.0  [initial ratification]
Added sections:
  - Core Principles (I–VI)
  - Technology Stack Constraints
  - Development Workflow
  - Governance
Modified principles: N/A (initial)
Removed sections: N/A (initial)
Templates requiring updates:
  ✅ .specify/memory/constitution.md  (this file)
  ⚠  .specify/templates/plan-template.md  (review "Constitution Check" alignment)
  ⚠  .specify/templates/spec-template.md  (add walking-skeleton + traceability constraints)
  ⚠  .specify/templates/tasks-template.md (add task types: escalation, tracing, memory)
Deferred TODOs:
  - TODO(CONFIDENCE_THRESHOLD): exact numeric threshold for auto-escalation not yet tuned; use 0.7 as initial guess
  - TODO(COST_CEILING): per-task cost ceiling not defined; add once real LLM usage observed
-->

# Agent Orchestration System Constitution

## Core Principles

### I. Walking Skeleton First

Every capability MUST be proven end-to-end in the simplest possible form before
being deepened. The order is: skeleton → multi-subtask → reviewer → working memory
→ long-term memory → human loop → tracing → polish. No phase may begin until the
prior phase passes a manual smoke test. Depth is never added to an unproven layer.

Rationale: Discovered plumbing failures early are cheap; discovered after three
phases of depth are expensive and demoralizing.

### II. Explicit State Over Implicit Behavior

Every agent decision, conditional edge, and state transition MUST be declared
explicitly — in LangGraph graph definitions and in the state machine table in
DESIGN.md — before any implementation touches that path. "It probably works" is not
acceptable. If an edge condition is not in the table, it does not exist yet.

Rationale: Implicit routing logic in LLM pipelines is the primary source of
untraceable bugs. Explicit edges make behavior auditable and testable.

### III. Traceability (NON-NEGOTIABLE)

Every tool call, agent decision, reviewer verdict, and escalation MUST emit a
structured JSON span written to Postgres. After any task completes (or fails), an
operator MUST be able to open a trace and answer: what happened, in what order, and
why did each step make its decision.

Tracing MUST NOT be cut to meet a deadline. It may be simplified (e.g., skip the
Streamlit tree view), but the span data itself is mandatory from Phase 1 onward.

Rationale: The system's value proposition includes explainability. A black-box
multi-agent pipeline is a liability, not a product.

### IV. Human-in-the-Loop Is a First-Class Citizen

Escalation triggers are concrete and enforced at the graph level — not advisory:

- Planning confidence below threshold → `APPROVE_PLAN` before execution
- Tool call fails twice on the same subtask → `APPROVE_ACTION`
- Any tool tagged `destructive=True` in the registry → `APPROVE_ACTION` before call
- Reviewer verdict == `escalate` → `APPROVE_ACTION`

Human resolution MUST be implemented as a real blocking queue (not a stub) before
the human-loop phase is considered complete. The Streamlit review UI is the
interface; it MUST display the full escalation context so the human has everything
needed to decide.

Rationale: An agent system without genuine human control is a liability in v1.
Stubbed escalation paths create false confidence.

### V. Real Tools Only in Production Paths

Specialist agents MUST use real tool implementations (web search, code execution,
etc.). Mocks are permitted in unit tests only. Integration tests and all manual
smoke tests MUST use real services or realistic sandboxes. No placeholder tool that
returns hardcoded output may survive past the skeleton phase.

Rationale: The system's reliability is only provable against real tool behavior.
Mocked tools mask integration failures that surface at the worst time.

### VI. Simplicity Over Completeness

This is not a general-purpose agent framework. Scope creep MUST be documented in
DESIGN.md under "Non-Goals" with a rationale — it is not silently dropped. Guiding
constraints:

- No auth/multi-tenant in v1
- No fine-tuning or custom models — off-the-shelf APIs only
- No distributed/multi-node execution — single machine
- Memory consolidation/decay is Phase 2; do not design for it in Phase 1
- UI polish is subordinate to functional correctness

When facing a build-vs-simplify decision, prefer the simpler path unless a
concrete, currently-relevant requirement demands otherwise (YAGNI).

## Technology Stack Constraints

The following stack is locked for v1. Deviations require updating this document
with a rationale before implementation:

| Layer | Choice | Notes |
|---|---|---|
| Orchestration | LangGraph | explicit state machine, checkpointing |
| Working memory | Redis | ephemeral, task-scoped |
| Long-term memory | ChromaDB | semantic retrieval across tasks |
| Persistent state | Postgres | tasks, plans, escalations, audit trail |
| Async execution | Celery + Redis | parallel specialist execution |
| Review/trace UI | Streamlit | functionality over polish |
| Tracing | Structured JSON spans → Postgres | OTel optional, not required |
| Package management | uv, Python 3.11 | project standard |
| LLM provider | Groq (default) + OpenAI (fallback) | switch via `PLANNING_PROVIDER` env var |

LLM model choices MUST use off-the-shelf APIs. The default is
`llama-3.3-70b-versatile` via Groq's OpenAI-compatible API; `gpt-4o-mini` via
OpenAI is the fallback.

## Development Workflow

1. **DESIGN.md is the source of truth** for entity schemas and the state machine
   table. Update it when decisions change — the doc should always reflect what the
   system actually does.
2. **Test after every build phase**, not just at the end. A phase is not complete
   until a manual smoke test passes against real services.
3. **No code without a passing state machine entry**: every conditional edge in
   LangGraph MUST appear in the DESIGN.md state machine table before the edge is
   wired.
4. **Open questions in DESIGN.md MUST be resolved before the phase that depends on
   them begins** (e.g., confidence threshold must be set before the planner is
   wired to the human queue).
5. All agent prompts, tool registry entries, and escalation triggers are code and
   MUST be version-controlled alongside the implementation.

## Governance

This constitution supersedes all other development practices for this project.
Amendments require:

1. A documented rationale (what changed and why)
2. An update to the Sync Impact Report (HTML comment at top of this file)
3. A version bump following semantic versioning:
   - **MAJOR**: principle removed, redefined, or made non-negotiable → negotiable
   - **MINOR**: new principle or section added
   - **PATCH**: wording clarification, typo fix, non-semantic refinement
4. An update to `LAST_AMENDED_DATE`

All implementation decisions MUST be verifiable against this constitution.
Complexity MUST be justified against Principle VI before being introduced.

TODO(CONFIDENCE_THRESHOLD): Tune the numeric auto-escalation threshold (initial
guess: 0.7) once real supervisor plans are observable. Update DESIGN.md §9 when
resolved.

TODO(COST_CEILING): Define per-task cost ceiling once real LLM usage is measured.
Add as an escalation trigger under Principle IV when resolved.

**Version**: 1.0.0 | **Ratified**: 2026-07-23 | **Last Amended**: 2026-07-23
