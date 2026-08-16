# Spec 04: Multi-subtask execution with dependencies

## What it does
Extend graph/build_graph.py to execute ALL subtasks in the plan, in an
order that respects each subtask's required_inputs (dependencies) —
not just the first one. Still research-specialist-only; still no
reviewer, no retries, no human escalation, no memory.

## Behavior
- After planning, iterate through plan.subtasks in an order where a
  subtask only runs after every subtask listed in its required_inputs
  has already completed (topological order — if you're not sure what
  that means, ask Claude Code to explain it before it implements this)
- Each completed subtask's AgentResult gets stored, keyed by subtask_id,
  so later subtasks CAN reference earlier outputs if needed
- If a subtask's assigned_specialist isn't "research" yet (since we only
  have one specialist built), skip it with a clear placeholder result
  rather than crashing — log clearly that it was skipped and why

## Graph state changes
Update GraphState: replace the single `result` field with
`results: dict[str, AgentResult]` (subtask_id -> AgentResult)

## Acceptance criteria
- scripts/test_graph.py updated to print ALL subtask results, in the
  order they actually executed
- Running a request that produces a plan with 2+ subtasks (some with
  dependencies) shows them executing in a valid dependency order
- If Step 1's planning ever produces a subtask assigned to a specialist
  we haven't built, it's skipped cleanly and visibly, not silently
  dropped or crashed on

## Out of scope
- No parallel execution — sequential is fine for now, even for
  independent subtasks with no dependency on each other
- No reviewer, no retries, no memory, no human escalation
- No new specialists — research only, others get the "skipped" placeholder