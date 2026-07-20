"""Manual smoke test for the supervisor's planning step.

Usage:
    uv run python scripts/test_planning.py              # prompts for a request
    uv run python scripts/test_planning.py "some task"  # non-interactive
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from agents.supervisor import make_plan


def main() -> None:
    if len(sys.argv) > 1:
        request = " ".join(sys.argv[1:])
    else:
        request = input("Task request: ").strip()
    if not request:
        print("No request given, exiting.")
        return

    plan = make_plan(request)

    print(f"\ntask_id:    {plan.task_id}")
    print(f"created_at: {plan.created_at.isoformat()}")
    print(f"confidence: {plan.confidence}")
    print(f"reasoning:  {plan.reasoning}\n")
    print(f"subtasks ({len(plan.subtasks)}):")
    for st in plan.subtasks:
        deps = ", ".join(st.required_inputs) if st.required_inputs else "none"
        print(f"  [{st.id}] {st.description}")
        print(f"       specialist: {st.assigned_specialist.value}  "
              f"complexity: {st.estimated_complexity}/5  "
              f"status: {st.status.value}  depends on: {deps}")
        print(f"       expected output: {st.expected_output_format}")


if __name__ == "__main__":
    main()
