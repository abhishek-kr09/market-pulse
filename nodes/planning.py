import json

from langchain_core.exceptions import LangChainException, OutputParserException
from langchain_core.messages import HumanMessage, SystemMessage
from pydantic import ValidationError

from llm import LLMConfigurationError, get_chat_model
from prompts.analysis_prompt import (
    SEARCH_PLAN_SYSTEM_PROMPT,
    SEARCH_RETRY_SYSTEM_PROMPT,
)
from schemas.search import SearchPlan
from state import ScoutState


def _structured_plan(
    system_prompt: str, user_context: dict[str, object]
) -> SearchPlan:
    model = get_chat_model().with_structured_output(SearchPlan)
    result = model.invoke(
        [
            SystemMessage(content=system_prompt),
            HumanMessage(content=json.dumps(user_context, ensure_ascii=False)),
        ]
    )
    if isinstance(result, SearchPlan):
        return result
    return SearchPlan.model_validate(result)


def _set_error(message: str) -> dict[str, object]:
    return {"status": "error", "validation_errors": [message]}


def plan_search_node(state: ScoutState) -> dict[str, object]:
    request = state.get("validated_request", {})
    context = {
        "job_role": request.get("job_role"),
        "location": request.get("location"),
        "experience_level": request.get("experience_level"),
        "work_mode": request.get("work_mode"),
        "currency": request.get("currency"),
        "required_fields": [
            "title_variations",
            "location",
            "country_code",
            "max_days_old",
            "target_postings",
        ],
    }
    try:
        plan = _structured_plan(SEARCH_PLAN_SYSTEM_PROMPT, context)
    except LLMConfigurationError as error:
        return _set_error(str(error))
    except (ValidationError, OutputParserException, ValueError) as error:
        return _set_error(f"Could not create a valid search plan: {error}")
    except LangChainException as error:
        return _set_error(f"LLM search planning failed: {error}")

    plan_data = plan.model_dump()
    requested_title = request.get("job_role")
    if isinstance(requested_title, str) and requested_title.casefold() not in {
        title.casefold() for title in plan.title_variations
    }:
        plan_data["title_variations"] = [
            requested_title,
            *plan.title_variations[:7],
        ]
    plan_data["location"] = request.get("location") or plan.location
    normalized_plan = SearchPlan.model_validate(plan_data)
    return {
        "search_plan": normalized_plan.model_dump(),
        "search_attempt": 0,
        "retry_count": 0,
        "search_history": [],
        "jobs": [],
        "warnings": [],
        "status": "search_planned",
        "validation_errors": [],
    }


def retry_search_node(state: ScoutState) -> dict[str, object]:
    request = state.get("validated_request", {})
    current_plan = SearchPlan.model_validate(state.get("search_plan", {}))
    history = state.get("search_history", [])
    searched_queries = [
        str(item.get("query", "")) for item in history if item.get("query")
    ]
    context = {
        "job_role": request.get("job_role"),
        "experience_level": request.get("experience_level"),
        "work_mode": request.get("work_mode"),
        "location": current_plan.location,
        "country_code": current_plan.country_code,
        "already_searched_queries": searched_queries,
        "unique_postings_found": len(state.get("jobs", [])),
        "broadened_attempt_number": state.get("retry_count", 0),
    }
    try:
        plan = _structured_plan(SEARCH_RETRY_SYSTEM_PROMPT, context)
    except LLMConfigurationError as error:
        return {
            "status": "analysis_ready_limited",
            "warnings": [
                f"Search broadening failed; continuing with collected postings: {error}"
            ],
        }
    except (ValidationError, OutputParserException, ValueError) as error:
        return {
            "status": "analysis_ready_limited",
            "warnings": [
                "Search broadening returned an invalid plan; continuing with "
                f"collected postings: {error}"
            ],
        }
    except LangChainException as error:
        return {
            "status": "analysis_ready_limited",
            "warnings": [
                "The LLM could not broaden the search; continuing with collected "
                f"postings: {error}"
            ],
        }

    already_searched = {query.casefold() for query in searched_queries}
    new_queries = [
        query
        for query in plan.title_variations
        if query.casefold() not in already_searched
    ]
    if not new_queries:
        return {
            "status": "analysis_ready_limited",
            "warnings": [
                "The broadened plan contained no new search terms; continuing "
                "with collected postings."
            ],
        }

    plan_data = plan.model_dump()
    plan_data["title_variations"] = new_queries
    plan_data["location"] = current_plan.location
    plan_data["country_code"] = current_plan.country_code
    plan_data["target_postings"] = current_plan.target_postings
    plan_data["max_days_old"] = current_plan.max_days_old
    return {
        "search_plan": SearchPlan.model_validate(plan_data).model_dump(),
        "search_attempt": state.get("search_attempt", 0),
        "status": "retry_planned",
    }
