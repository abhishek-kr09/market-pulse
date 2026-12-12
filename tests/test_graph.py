from langgraph.types import Command

from graph import build_intake_graph


def test_complete_request_validates_without_pausing() -> None:
    app = build_intake_graph()
    result = app.invoke(
        {
            "request": {
                "job_role": "Data Analyst",
                "location": "Bengaluru",
                "experience_level": "mid-level",
                "work_mode": "hybrid",
                "currency": "inr",
            }
        },
        config={"configurable": {"thread_id": "clear-request"}},
    )

    assert result["status"] == "request_validated"
    assert result["validated_request"]["work_mode"] == "hybrid"
    assert result["validated_request"]["currency"] == "INR"
    assert not result.get("__interrupt__")


def test_ambiguous_request_pauses_and_resumes_on_same_thread() -> None:
    app = build_intake_graph()
    config = {"configurable": {"thread_id": "ambiguous-request"}}
    paused = app.invoke(
        {"request": {"job_role": "Engineer", "location": "Texas"}},
        config=config,
    )

    assert paused["status"] == "clarification_required"
    interrupt_value = paused["__interrupt__"][0].value
    assert 1 <= len(interrupt_value["questions"]) <= 3

    resumed = app.invoke(
        Command(
            resume={
                "job_role": "Data Engineer",
                "experience_level": "senior",
                "work_mode": "on-site",
            }
        ),
        config=config,
    )

    assert resumed["status"] == "request_validated"
    assert resumed["validated_request"]["job_role"] == "Data Engineer"
    assert resumed["validated_request"]["work_mode"] == "on-site"
    assert not resumed.get("__interrupt__")


def test_invalid_work_mode_returns_validation_error() -> None:
    app = build_intake_graph()
    result = app.invoke(
        {
            "request": {
                "job_role": "Data Analyst",
                "location": "Bengaluru",
                "experience_level": "mid-level",
                "work_mode": "sometimes remote",
            }
        },
        config={"configurable": {"thread_id": "invalid-work-mode"}},
    )

    assert result["status"] == "error"
    assert any("work_mode" in error for error in result["validation_errors"])
