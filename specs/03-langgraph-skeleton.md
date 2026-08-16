# Spec 03: LangGraph walking skeleton

## What it does
Wire the existing make_plan() (agents/supervisor.py) and
run_research_specialist() (agents/specialists/research.py) into a
minimal LangGraph graph. This is the walking skeleton from DESIGN.md
section 8 — one path, no branching, no retries, no reviewer, no memory,
no human escalation. The goal is proving the LangGraph plumbing itself
works, using functions we've already tested individually.

## Flow
1. Node "plan": takes the user's request (string), calls make_plan(),
   stores the resulting ExecutionPlan in graph state
2. Node "execute_first_subtask": takes plan.subtasks[0] (only the first
   subtask — no looping over multiple yet), calls
   run_research_specialist(), stores the AgentResult in graph state
3. Return the AgentResult as the graph's final output

## Graph state
Define a TypedDict or Pydantic model for the graph state containing at
minimum: user_request (str), plan (ExecutionPlan | None),
result (AgentResult | None)

## Acceptance criteria
- graph/build_graph.py exports a compiled LangGraph graph
- scripts/test_graph.py: CLI that takes a user request, runs it through
  the graph, prints the plan AND the final result
- Running with "find the top 3 project management tools and their
  pricing" produces a valid plan and a valid AgentResult with real tool
  calls in it

## Out of scope
- Only the FIRST subtask executes — no iteration over multiple subtasks yet
- No reviewer, no retries, no conditional edges, no memory, no human escalation
- Only the research specialist — no other specialist types wired in yet