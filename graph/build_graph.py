"""LangGraph multi-subtask execution (spec 04).

Two nodes:
  plan → execute_subtasks

execute_subtasks runs ALL subtasks in topological order (dependencies
before dependents) using Kahn's algorithm. Research subtasks call
run_research_specialist(); any other specialist type is skipped with a
placeholder AgentResult rather than crashing.
"""

from collections import deque
from typing import TypedDict

from langgraph.graph import StateGraph, END

from agents.supervisor import make_plan
from agents.specialists.research import run_research_specialist
from models.entities import AgentResult, ExecutionPlan, SpecialistType, Subtask


class GraphState(TypedDict):
    user_request: str
    plan: ExecutionPlan | None
    results: dict[str, AgentResult]   # subtask_id → AgentResult


def _topological_order(subtasks: list[Subtask]) -> list[Subtask]:
    """Return subtasks in an order where every dependency comes before its dependent.

    Uses Kahn's algorithm:
    1. Build an in-degree count (how many unmet deps each subtask has).
    2. Seed the queue with subtasks whose in-degree is 0 (no deps).
    3. Pop one, append it to the result, decrement the in-degree of every
       subtask that listed it as a dependency.
    4. Any subtask whose in-degree just hit 0 joins the queue.
    5. Repeat until the queue is empty.

    If we process fewer subtasks than the total, a cycle exists — the
    supervisor prompt forbids cycles, so we raise rather than silently
    producing a partial order.
    """
    by_id = {st.id: st for st in subtasks}
    in_degree = {st.id: len(st.required_inputs) for st in subtasks}

    # Map each node to the set of nodes that depend on it (reverse edges).
    dependents: dict[str, list[str]] = {st.id: [] for st in subtasks}
    for st in subtasks:
        for dep_id in st.required_inputs:
            dependents[dep_id].append(st.id)

    queue: deque[str] = deque(st_id for st_id, deg in in_degree.items() if deg == 0)
    ordered: list[Subtask] = []

    while queue:
        st_id = queue.popleft()
        ordered.append(by_id[st_id])
        for dependent_id in dependents[st_id]:
            in_degree[dependent_id] -= 1
            if in_degree[dependent_id] == 0:
                queue.append(dependent_id)

    if len(ordered) != len(subtasks):
        cycle_ids = [st.id for st in subtasks if st.id not in {s.id for s in ordered}]
        raise ValueError(f"Dependency cycle detected among subtasks: {cycle_ids}")

    return ordered


def _skip_placeholder(subtask: Subtask) -> AgentResult:
    """Return a clearly-marked placeholder for unsupported specialist types."""
    print(
        f"  [SKIP] {subtask.id} assigned to '{subtask.assigned_specialist.value}' "
        f"— specialist not yet built, skipping."
    )
    return AgentResult(
        subtask_id=subtask.id,
        specialist=subtask.assigned_specialist,
        output=f"[SKIPPED] Specialist '{subtask.assigned_specialist.value}' is not yet implemented.",
        tool_calls=[],
        reasoning=f"Skipped: only the research specialist is available in this build.",
        confidence=0.0,
    )


def plan_node(state: GraphState) -> dict:
    execution_plan = make_plan(state["user_request"])
    return {"plan": execution_plan}


def execute_subtasks_node(state: GraphState) -> dict:
    ordered = _topological_order(state["plan"].subtasks)
    results: dict[str, AgentResult] = {}

    print(f"\nExecution order: {' → '.join(st.id for st in ordered)}\n")

    for subtask in ordered:
        print(f"  Running [{subtask.id}] ({subtask.assigned_specialist.value}): {subtask.description}")
        if subtask.assigned_specialist == SpecialistType.RESEARCH:
            result = run_research_specialist(subtask)
        else:
            result = _skip_placeholder(subtask)
        results[subtask.id] = result
        print(f"  Done    [{subtask.id}] — {len(result.tool_calls)} tool call(s), confidence {result.confidence}\n")

    return {"results": results}


def build_graph():
    graph = StateGraph(GraphState)

    graph.add_node("plan", plan_node)
    graph.add_node("execute_subtasks", execute_subtasks_node)

    graph.set_entry_point("plan")
    graph.add_edge("plan", "execute_subtasks")
    graph.add_edge("execute_subtasks", END)

    return graph.compile()


compiled_graph = build_graph()
