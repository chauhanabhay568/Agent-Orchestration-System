"""Manual smoke test for the research specialist.

Usage:
    uv run python scripts/test_specialist.py
    uv run python scripts/test_specialist.py "find the top 5 databases for time series data"
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from agents.specialists.research import run_research_specialist
from models.entities import SpecialistType, Subtask


def main() -> None:
    description = (
        " ".join(sys.argv[1:])
        if len(sys.argv) > 1
        else "find the top 3 CRM tools and their official websites"
    )

    subtask = Subtask(
        id="s1",
        description=description,
        assigned_specialist=SpecialistType.RESEARCH,
        required_inputs=[],
        expected_output_format=(
            "markdown list with tool name, one-line description, "
            "and official website URL for each"
        ),
        estimated_complexity=2,
    )

    print(f"subtask: {description!r}\n")
    result = run_research_specialist(subtask)

    print(f"subtask_id:  {result.subtask_id}")
    print(f"specialist:  {result.specialist.value}")
    print(f"confidence:  {result.confidence}")
    print(f"reasoning:   {result.reasoning}")

    print(f"\ntool_calls ({len(result.tool_calls)}):")
    for i, tc in enumerate(result.tool_calls, 1):
        print(f"  [{i}] {tc.tool_name}({json.dumps(tc.inputs)})")
        print(f"       latency: {tc.latency_ms}ms  success: {tc.success}")
        if tc.error:
            print(f"       error: {tc.error}")
        if tc.output:
            # Show just the first result's title/url to keep output readable
            first = tc.output[0] if isinstance(tc.output, list) else tc.output
            print(f"       first result: {first.get('title', '')} — {first.get('url', '')}")

    print(f"\noutput:\n{result.output}")


if __name__ == "__main__":
    main()
