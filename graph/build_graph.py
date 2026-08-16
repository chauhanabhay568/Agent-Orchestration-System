"""Minimal LangGraph walking skeleton (spec 03).

Two nodes in a straight line:
  plan → execute_first_subtask

State travels as a TypedDict between nodes; each node returns a dict
with only the keys it wants to update.
"""

from typing import TypedDict

from langgraph.graph import StateGraph, END

from agents.supervisor import make_plan
from agents.specialists.research import run_research_specialist
from models.entities import AgentResult, ExecutionPlan


class GraphState(TypedDict):
    user_request: str
    plan: ExecutionPlan | None
    result: AgentResult | None


def plan_node(state: GraphState) -> dict:
    execution_plan = make_plan(state["user_request"])
    return {"plan": execution_plan}


def execute_first_subtask_node(state: GraphState) -> dict:
    first_subtask = state["plan"].subtasks[0]
    agent_result = run_research_specialist(first_subtask)
    return {"result": agent_result}


def build_graph():
    graph = StateGraph(GraphState)

    graph.add_node("plan", plan_node)
    graph.add_node("execute_first_subtask", execute_first_subtask_node)

    graph.set_entry_point("plan")
    graph.add_edge("plan", "execute_first_subtask")
    graph.add_edge("execute_first_subtask", END)

    return graph.compile()


compiled_graph = build_graph()
