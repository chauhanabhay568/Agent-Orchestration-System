"""CLI smoke-test for multi-subtask execution (spec 04).

Usage:
    PYTHONPATH=. python scripts/test_graph.py "your request here"
    PYTHONPATH=. python scripts/test_graph.py   # runs the default request
"""

import sys

from graph.build_graph import compiled_graph

DEFAULT_REQUEST = (
    "find the top 3 project management tools, compare their pricing, "
    "then summarize which is best for a 5-person startup"
)


def main() -> None:
    user_request = " ".join(sys.argv[1:]) if len(sys.argv) > 1 else DEFAULT_REQUEST

    print(f"\n{'='*70}")
    print(f"REQUEST: {user_request}")
    print(f"{'='*70}\n")

    final_state = compiled_graph.invoke({
        "user_request": user_request,
        "plan": None,
        "results": {},
    })

    plan = final_state["plan"]
    print("PLAN")
    print(f"  task_id   : {plan.task_id}")
    print(f"  confidence: {plan.confidence}")
    print(f"  reasoning : {plan.reasoning}")
    print(f"  subtasks  : {len(plan.subtasks)}")
    for st in plan.subtasks:
        deps = f"depends on {st.required_inputs}" if st.required_inputs else "no deps"
        print(f"    [{st.id}] {st.assigned_specialist.value} — {st.description} ({deps})")

    print(f"\n{'='*70}")
    print("RESULTS (in execution order)")
    print(f"{'='*70}\n")

    results: dict = final_state["results"]
    for subtask_id, result in results.items():
        skipped = result.confidence == 0.0
        label = "SKIPPED" if skipped else "DONE"
        print(f"[{label}] {subtask_id} — specialist: {result.specialist.value}")
        if not skipped:
            print(f"  tool calls : {len(result.tool_calls)}")
            for tc in result.tool_calls:
                status = "OK" if tc.success else "FAIL"
                print(f"    [{status}] {tc.tool_name}({tc.inputs}) — {tc.latency_ms}ms")
        print(f"\nOUTPUT:\n{result.output}")
        print(f"\n{'-'*70}\n")

    print(f"{'='*70}\n")


if __name__ == "__main__":
    main()
