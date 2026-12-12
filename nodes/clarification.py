from langgraph.types import interrupt

from state import HiringRequest, ScoutState


REQUEST_FIELDS = set(HiringRequest.model_fields)


def clarification_node(state: ScoutState) -> dict[str, object]:
    answers = interrupt(
        {
            "questions": state.get("clarification_questions", []),
            "request": state.get("validated_request", {}),
            "expected_answer_format": {
                "job_role": "e.g. Data Analyst",
                "location": "e.g. Bengaluru",
                "experience_level": "e.g. mid-level",
                "work_mode": "remote, hybrid, or on-site",
                "currency": "optional three-letter code, e.g. INR",
            },
        }
    )
    if not isinstance(answers, dict):
        return {
            "status": "error",
            "validation_errors": [
                "Clarification answers must be provided as a field-to-answer object."
            ],
        }

    unexpected_fields = set(answers) - REQUEST_FIELDS
    if unexpected_fields:
        return {
            "status": "error",
            "validation_errors": [
                "Unsupported clarification field(s): "
                + ", ".join(sorted(str(field) for field in unexpected_fields))
            ],
        }

    request = dict(state.get("request", {}))
    request.update(answers)
    clarification_answers = dict(state.get("clarification_answers", {}))
    clarification_answers.update(answers)
    return {
        "request": request,
        "clarification_answers": clarification_answers,
        "clarification_rounds": state.get("clarification_rounds", 0) + 1,
        "status": "clarification_received",
        "validation_errors": [],
    }
