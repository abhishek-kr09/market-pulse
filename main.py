import argparse
import json
from pathlib import Path
from uuid import uuid4

from langgraph.types import Command

from graph import graph


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Scout a live talent market from a hiring request."
    )
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--request", help="Hiring request as a JSON object")
    source.add_argument(
        "--request-file",
        type=Path,
        help="Path to a JSON file containing the hiring request",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    try:
        if args.request_file:
            request = json.loads(args.request_file.read_text(encoding="utf-8"))
        else:
            request = json.loads(args.request)
    except json.JSONDecodeError as error:
        raise SystemExit(
            f"Invalid request JSON: {error.msg} at character {error.pos}. "
            "For PowerShell, prefer --request-file to avoid quote parsing issues."
        ) from error
    if not isinstance(request, dict):
        raise ValueError("The hiring request JSON must be an object.")

    thread_id = str(uuid4())
    config = {"configurable": {"thread_id": thread_id}}
    result = graph.invoke({"request": request}, config=config)

    while result.get("__interrupt__"):
        interrupt_value = result["__interrupt__"][0].value
        print("Please clarify the request:")
        for question in interrupt_value["questions"]:
            answer = input(f"- {question['prompt']} ").strip()
            interrupt_value.setdefault("answers", {})[question["field"]] = answer
        result = graph.invoke(
            Command(resume=interrupt_value["answers"]),
            config=config,
        )

    if result.get("status") == "report_complete":
        print("=== Structured JSON report ===")
        print(result["report_json"])
        print("\n=== Markdown report ===\n")
        print(result["report_markdown"])
        return

    postings = result.get("jobs", [])
    output = {
        "status": result.get("status"),
        "validated_request": result.get("validated_request"),
        "search_plan": result.get("search_plan"),
        "search_history": result.get("search_history", []),
        "postings_collected": len(postings),
        "postings_preview": [
            {
                key: posting.get(key)
                for key in (
                    "evidence_id",
                    "title",
                    "company",
                    "location",
                    "created",
                    "url",
                    "salary_min",
                    "salary_max",
                    "salary_currency",
                    "salary_period",
                )
            }
            for posting in postings[:20]
        ],
        "market_analysis": result.get("market_analysis"),
        "warnings": result.get("warnings", []),
        "validation_errors": result.get("validation_errors", []),
    }
    print(json.dumps(output, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
