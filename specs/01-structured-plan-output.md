# Spec 01: Structured plan output

## What it does

A plain Python function that takes a user's task request (a string) and
returns a valid ExecutionPlan, using the OpenAI API's structured output
feature. No LangGraph, no agent classes, no tools yet — just prove we can
reliably get well-formed structured output from the LLM.

## Input

A single string: the user's task request

e.g. "Research the top 3 CRM tools and compare their pricing"

## Output

An ExecutionPlan object (see DESIGN.md section 3) containing:

- a list of 2-4 Subtask objects, each with description, assigned_specialist,
  required_inputs, expected_output_format, estimated_complexity
- a confidence score (0-1)
- reasoning (why it decomposed the task this way)

## Acceptance criteria

- Given a task request, returns a valid ExecutionPlan matching the Pydantic
  schema exactly (no manual JSON parsing/fixing — use the API's native
  structured output / function calling to enforce the schema)
- If the LLM returns something that doesn't validate, the function should
  raise a clear error, not silently fail
- Include a small CLI script (scripts/test_planning.py) that lets me type
  a request and see the printed ExecutionPlan

## Out of scope for this step

- No LangGraph
- No actual specialist execution
- No tools
- No memory (Redis/ChromaDB)
- No human escalation
