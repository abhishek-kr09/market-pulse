from pydantic import ValidationError

from state import HiringRequest, ScoutState


GENERIC_JOB_TITLES = {
    "analyst",
    "designer",
    "developer",
    "engineer",
    "manager",
}


def build_clarification_questions(
    request: HiringRequest,
) -> list[dict[str, str]]:
    questions: list[dict[str, str]] = []
    if not request.job_role:
        questions.append(
            {"field": "job_role", "prompt": "What job title should we research?"}
        )
    elif request.job_role.casefold() in GENERIC_JOB_TITLES:
        questions.append(
            {
                "field": "job_role",
                "prompt": (
                    f"What kind of {request.job_role} should we research "
                    "(for example, Data Analyst)?"
                ),
            }
        )

    if not request.location:
        questions.append(
            {
                "field": "location",
                "prompt": "Which city, region, or country should we search?",
            }
        )
    if not request.experience_level:
        questions.append(
            {
                "field": "experience_level",
                "prompt": "What experience level are you hiring for?",
            }
        )
    if not request.work_mode:
        questions.append(
            {
                "field": "work_mode",
                "prompt": "Is the role remote, hybrid, or on-site?",
            }
        )
    return questions[:3]


def intake_node(state: ScoutState) -> dict[str, object]:
    try:
        request = HiringRequest.model_validate(state.get("request", {}))
    except ValidationError as error:
        messages = [
            f"{'.'.join(str(part) for part in item['loc'])}: {item['msg']}"
            for item in error.errors()
        ]
        return {
            "status": "error",
            "validation_errors": messages,
            "clarification_questions": [],
        }

    normalized_request = request.model_dump()
    questions = build_clarification_questions(request)
    questions_asked = list(state.get("questions_asked", []))
    known_prompts = {question["prompt"] for question in questions_asked}
    for question in questions:
        if question["prompt"] not in known_prompts:
            questions_asked.append(question)
            known_prompts.add(question["prompt"])

    if questions:
        rounds = state.get("clarification_rounds", 0)
        if rounds >= 2:
            return {
                "status": "error",
                "validated_request": normalized_request,
                "clarification_questions": [],
                "questions_asked": questions_asked,
                "validation_errors": [
                    "The request is still incomplete after two clarification rounds."
                ],
            }
        return {
            "status": "clarification_required",
            "validated_request": normalized_request,
            "clarification_questions": questions,
            "questions_asked": questions_asked,
            "validation_errors": [],
        }

    return {
        "status": "request_validated",
        "validated_request": normalized_request,
        "clarification_questions": [],
        "questions_asked": questions_asked,
        "validation_errors": [],
    }
