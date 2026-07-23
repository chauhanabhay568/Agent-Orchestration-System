# Feature Specification: Agent Orchestration System

**Feature Branch**: `003-agent-orchestration-system`

**Created**: 2026-07-23

**Status**: Draft

**Input**: Multi-agent pipeline where a Supervisor plans and decomposes complex tasks, delegates to tool-using Specialist agents, passes results to a Reviewer, escalates to a human when confidence is low or actions are sensitive, and stores lessons learned in long-term memory to improve future planning.

---

## User Scenarios & Testing

### User Story 1 — Submit a Task and Receive a Completed Result (Priority: P1)

A user submits a complex research or analysis request. The system autonomously plans the task, delegates subtasks to appropriate specialists, reviews the results, and returns a final synthesised output — without the user needing to intervene.

**Why this priority**: This is the core value proposition. Everything else builds on this working end-to-end.

**Independent Test**: Submit "Research the top 3 open-source LLM orchestration frameworks and summarise their trade-offs." Verify a structured output is returned with evidence of subtask execution and a final synthesis.

**Acceptance Scenarios**:

1. **Given** a user submits a multi-step research task, **When** the system processes it, **Then** the Supervisor produces an execution plan with at least 2 subtasks, each assigned to an appropriate specialist, and the final output synthesises all subtask results.
2. **Given** a subtask requires a tool (e.g., web search), **When** the specialist runs it, **Then** the tool is called with real inputs and its output is incorporated into the result — not mocked or hardcoded.
3. **Given** the task completes, **When** the user inspects the output, **Then** a reasoning trace is available showing what each agent did and why.

---

### User Story 2 — Reviewer Catches and Corrects Low-Quality Work (Priority: P2)

After a specialist completes a subtask, a Reviewer agent evaluates the output. If quality is insufficient, the specialist is asked to retry with feedback. If quality is unrecoverable, the issue escalates to a human.

**Why this priority**: Without review, the system cannot self-correct. This is required before long-term memory adds any value.

**Independent Test**: Configure a specialist to return a deliberately poor result. Verify the Reviewer rejects it, the specialist retries with feedback, and the second attempt produces an improved result.

**Acceptance Scenarios**:

1. **Given** a specialist returns an output below the quality threshold, **When** the Reviewer evaluates it, **Then** the Reviewer issues a reject verdict with specific feedback and the specialist retries.
2. **Given** a specialist fails to meet quality after the allowed retries, **When** the Reviewer evaluates the final attempt, **Then** the verdict is `escalate` and a human escalation is triggered.
3. **Given** a specialist returns acceptable output, **When** the Reviewer evaluates it, **Then** the verdict is `approve` and the next subtask or synthesis begins.

---

### User Story 3 — Human Approves Sensitive or Uncertain Actions (Priority: P3)

When the Supervisor has low confidence in its plan, or a specialist is about to execute a destructive/sensitive operation, the system pauses and presents the action to a human for approval via a review interface. The task resumes only after the human responds.

**Why this priority**: Human-in-the-loop is a hard requirement but depends on the review loop (US2) and end-to-end flow (US1) working first.

**Independent Test**: Submit a task where a tool is tagged as destructive. Verify the system pauses before tool execution, the review interface shows the escalation context, and the task resumes correctly after the human approves.

**Acceptance Scenarios**:

1. **Given** the Supervisor's planning confidence is below the threshold, **When** planning completes, **Then** the system presents the plan to a human for approval before any specialist executes.
2. **Given** a specialist is about to call a tool tagged as destructive, **When** the tool call is prepared, **Then** execution is paused and the human receives full context (tool name, inputs, subtask description) to approve or reject.
3. **Given** a human approves an escalation, **When** the resolution is recorded, **Then** the task resumes from the paused step with no data loss.
4. **Given** a human rejects a plan-level escalation, **When** the rejection is recorded, **Then** the Supervisor replans from scratch using the human's feedback.

---

### User Story 4 — Long-Term Memory Improves Future Planning (Priority: P4)

After a task completes, the system records what worked (and what didn't) in a persistent memory store. When a similar task arrives later, the Supervisor retrieves relevant past lessons and uses them to produce a better initial plan.

**Why this priority**: Memory requires the full pipeline (US1–US3) to exist first; no lesson can be recorded without a completed task.

**Independent Test**: Run a task, then run a semantically similar task. Verify that (a) the first task's lesson is stored, and (b) the second task's planning prompt includes retrieved memory content that demonstrably influences the plan.

**Acceptance Scenarios**:

1. **Given** a task completes successfully, **When** the system finalises, **Then** a memory entry is written capturing the task summary, approach used, tools used, and whether it worked.
2. **Given** a new task arrives that is semantically similar to a past task, **When** the Supervisor plans, **Then** the top-N relevant memory entries are retrieved and injected into the planning prompt.
3. **Given** memory entries are available, **When** two similar tasks are run back-to-back, **Then** the second task's plan visibly differs from the first in a way attributable to the retrieved memory.

---

### Edge Cases

- What happens when all specialists fail on a subtask after maximum retries?
- What happens when long-term memory retrieval returns no relevant entries?
- What happens when a human does not respond to an escalation within a reasonable window?
- What happens when a subtask's required inputs (from a prior subtask) are missing or failed?
- What happens when the Supervisor produces a plan with zero subtasks or a single malformed subtask?

---

## Requirements

### Functional Requirements

- **FR-001**: The system MUST accept a free-text task description from a user and return a structured final output.
- **FR-002**: The Supervisor MUST decompose every task into one or more subtasks, each assigned to a named specialist type, before any execution begins.
- **FR-003**: The Supervisor MUST attach a confidence score to each plan; plans below the confidence threshold MUST be presented to a human for approval before execution.
- **FR-004**: Specialist agents MUST execute subtasks using real tool implementations (web search, code execution, etc.); no mocked tool output is permitted in production execution paths.
- **FR-005**: A Reviewer agent MUST evaluate every specialist output before the result is accepted or passed downstream.
- **FR-006**: The Reviewer MUST support three verdicts: `approve`, `reject` (with retry), and `escalate` (to human).
- **FR-007**: Specialists MUST retry rejected subtasks with the Reviewer's feedback; the maximum retry count is configurable.
- **FR-008**: Any tool tagged `destructive=True` in the tool registry MUST trigger a human `APPROVE_ACTION` escalation before execution.
- **FR-009**: Human escalations MUST be delivered to a review interface that displays the full context needed to decide (plan, subtask, tool inputs, reason for escalation).
- **FR-010**: The system MUST resume a paused task from the exact point of escalation after a human resolves it, with no data loss.
- **FR-011**: Every completed task MUST produce a structured trace — an ordered log of agent actions, tool calls, and decisions — persisted for post-hoc inspection.
- **FR-012**: After every task completes, the system MUST write a memory entry capturing the task summary, approach, tools used, and outcome.
- **FR-013**: Before planning a new task, the Supervisor MUST query long-term memory and inject the top-N relevant past lessons into its planning context.
- **FR-014**: The system MUST support at least two specialist types with distinct real tools operational in v1 (research and one other).

### Key Entities

- **Task**: The top-level unit of work submitted by a user; contains the plan, results, escalations, and final status.
- **ExecutionPlan**: The Supervisor's decomposition of a Task into ordered Subtasks with a confidence score and reasoning.
- **Subtask**: A single delegatable unit of work, assigned to a specialist, with dependency tracking and retry count.
- **AgentResult**: The output produced by a specialist for a subtask, including tool calls made and confidence.
- **ReviewDecision**: The Reviewer's verdict on an AgentResult — approve, reject, or escalate — with a quality score and feedback.
- **Escalation**: A paused decision point requiring human input, with level, reason, context, and resolution.
- **MemoryEntry**: A persisted lesson from a completed task, with semantic embedding for retrieval.
- **ToolCall**: A recorded invocation of a tool, including inputs, output, latency, and success status.

---

## Success Criteria

- **SC-001**: A non-trivial multi-step task (requiring at least 2 specialist invocations) completes end-to-end without manual intervention in the non-escalation path.
- **SC-002**: When a specialist produces a low-quality result, the Reviewer's rejection causes an improved result on retry in at least 80% of observed cases.
- **SC-003**: Human escalation is triggered for every tool call tagged destructive, with 0% bypass rate.
- **SC-004**: A human reviewing an escalation can understand what the system is asking and why, using only the information shown in the review interface — no separate system access needed.
- **SC-005**: After two similar tasks are run, the second task's plan demonstrably incorporates a lesson from the first (verified by inspecting the planning prompt and memory retrieval log).
- **SC-006**: Any completed task can be fully reconstructed from its trace — every agent action, tool call, and decision is recorded and human-readable.
- **SC-007**: The system completes a standard research task (2–3 subtasks, no escalation) within 3 minutes on a single developer machine.

---

## Assumptions

- Single-user, local/development deployment only — no authentication, multi-tenancy, or production hardening required in v1.
- The user interacts via an API endpoint (task submission) and a Streamlit interface (human review and trace inspection).
- "Sensitive" and "destructive" operations are defined at the tool-registry level via a `destructive=True` tag — not inferred by the agent at runtime.
- Off-the-shelf LLM APIs are used exclusively; no fine-tuning or custom model deployment.
- Memory consolidation, decay, and importance-based pruning are out of scope for v1.
- The confidence threshold for plan-level escalation is configurable and starts at 0.7 (to be tuned once real plans are observable).
- Streamlit is sufficient for the review UI; no React or custom frontend required in v1.
- Parallel subtask execution (via Celery) is available but sequencing correctness is higher priority than maximising parallelism in v1.
