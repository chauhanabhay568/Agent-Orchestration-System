"""CLI smoke-test for the LangGraph walking skeleton (spec 03).

Usage:
    python scripts/test_graph.py "find the top 3 project management tools and their pricing"
    python scripts/test_graph.py  # runs the default query above
"""

import sys

from graph.build_graph import compiled_graph

DEFAULT_REQUEST = "find the top 3 project management tools and their pricing"


def main() -> None:
    user_request = " ".join(sys.argv[1:]) if len(sys.argv) > 1 else DEFAULT_REQUEST

    print(f"\n{'='*70}")
    print(f"REQUEST: {user_request}")
    print(f"{'='*70}\n")

    final_state = compiled_graph.invoke({"user_request": user_request, "plan": None, "result": None})

    plan = final_state["plan"]
    print("PLAN")
    print(f"  task_id   : {plan.task_id}")
    print(f"  confidence: {plan.confidence}")
    print(f"  reasoning : {plan.reasoning}")
    print(f"  subtasks  : {len(plan.subtasks)}")
    for st in plan.subtasks:
        print(f"    [{st.id}] {st.assigned_specialist.value} — {st.description}")

    print(f"\n{'='*70}\n")

    result = final_state["result"]
    print("RESULT (first subtask only)")
    print(f"  subtask_id: {result.subtask_id}")
    print(f"  specialist: {result.specialist.value}")
    print(f"  confidence: {result.confidence}")
    print(f"  tool calls: {len(result.tool_calls)}")
    for tc in result.tool_calls:
        status = "OK" if tc.success else "FAIL"
        print(f"    [{status}] {tc.tool_name}({tc.inputs}) — {tc.latency_ms}ms")
    print(f"\nOUTPUT:\n{result.output}")
    print(f"\n{'='*70}\n")


if __name__ == "__main__":
    main()
