import json
from typing import Any

from langchain_core.exceptions import LangChainException, OutputParserException
from langchain_core.messages import HumanMessage, SystemMessage
from pydantic import ValidationError

from llm import LLMConfigurationError, get_chat_model
from prompts.analysis_prompt import SEARCH_TOOL_SYSTEM_PROMPT
from schemas.search import SearchPlan
from state import ScoutState
from tools.jobs_api import JobsAPIError, search_adzuna_jobs
from utils.deduplication import deduplicate_jobs


MAX_TOOL_CALLS_PER_ATTEMPT = 5


def _set_error(message: str) -> dict[str, object]:
    return {"status": "error", "validation_errors": [message]}


def _search_key(query: str, page: int) -> tuple[str, int]:
    return query.casefold().strip(), page


def fetch_jobs_node(state: ScoutState) -> dict[str, object]:
    try:
        plan = SearchPlan.model_validate(state.get("search_plan", {}))
    except ValidationError as error:
        return _set_error(f"Cannot fetch postings without a valid search plan: {error}")

    history = list(state.get("search_history", []))
    previously_searched = {
        _search_key(str(item.get("query", "")), int(item.get("page", 1)))
        for item in history
    }
    tool_context = {
        "search_plan": plan.model_dump(),
        "previously_searched_queries": [
            {"query": item.get("query"), "page": item.get("page")}
            for item in history
        ],
        "instruction": (
            "Call the search_adzuna_jobs tool for up to five distinct planned "
            "title variations."
        ),
    }
    try:
        response = get_chat_model().bind_tools([search_adzuna_jobs]).invoke(
            [
                SystemMessage(content=SEARCH_TOOL_SYSTEM_PROMPT),
                HumanMessage(
                    content=json.dumps(tool_context, ensure_ascii=False)
                ),
            ]
        )
    except LLMConfigurationError as error:
        return _set_error(str(error))
    except (OutputParserException, ValueError) as error:
        return _set_error(f"LLM could not select job searches: {error}")
    except LangChainException as error:
        return _set_error(f"LLM job-search selection failed: {error}")

    tool_calls = getattr(response, "tool_calls", [])
    if not tool_calls:
        return _set_error(
            "The LLM did not select the Adzuna search tool; no postings were fetched."
        )
    if len(tool_calls) > MAX_TOOL_CALLS_PER_ATTEMPT:
        return _set_error(
            f"The LLM selected more than {MAX_TOOL_CALLS_PER_ATTEMPT} searches "
            "in one attempt; no tool calls were run."
        )

    found_jobs: list[dict[str, Any]] = []
    completed_searches: list[dict[str, str | int]] = []
    remaining_target = max(
        plan.target_postings - len(state.get("jobs", [])), 0
    )
    try:
        for tool_call in tool_calls:
            if remaining_target == 0:
                break
            if tool_call.get("name") != search_adzuna_jobs.name:
                return _set_error(
                    f"The LLM requested an unsupported tool: {tool_call.get('name')}."
                )
            arguments = tool_call.get("args")
            if not isinstance(arguments, dict):
                return _set_error("The LLM returned invalid Adzuna search arguments.")
            query = arguments.get("query")
            if not isinstance(query, str) or not query.strip():
                return _set_error("The LLM returned an empty Adzuna query.")
            page = arguments.get("page", 1)
            if (
                not isinstance(page, int)
                or isinstance(page, bool)
                or not 1 <= page <= 10
            ):
                return _set_error("The LLM returned an invalid Adzuna result page.")
            if _search_key(query, page) in previously_searched:
                continue

            results_per_page = arguments.get("results_per_page", 50)
            if not isinstance(results_per_page, int) or isinstance(
                results_per_page, bool
            ):
                return _set_error(
                    "The LLM returned an invalid Adzuna page size."
                )
            call_arguments = {
                "query": query.strip(),
                "location": plan.location,
                "country_code": plan.country_code,
                "results_per_page": min(
                    max(results_per_page, 1), 50, remaining_target
                ),
                "page": page,
                "max_days_old": plan.max_days_old,
            }
            results = search_adzuna_jobs.invoke(call_arguments)
            for posting in results:
                if isinstance(posting, dict):
                    job = dict(posting)
                    job["search_query"] = query.strip()
                    job["search_page"] = page
                    found_jobs.append(job)
            remaining_target = max(
                remaining_target - len(results),
                0,
            )
            completed_searches.append(
                {
                    "query": query.strip(),
                    "page": page,
                    "location": plan.location,
                    "country_code": plan.country_code,
                }
            )
            previously_searched.add(_search_key(query, page))
    except JobsAPIError as error:
        return {
            "status": "error",
            "validation_errors": [str(error)],
            "jobs": state.get("jobs", []),
            "search_history": history,
        }
    except ValidationError as error:
        return _set_error(f"Adzuna tool arguments were invalid: {error}")

    all_jobs = deduplicate_jobs([*state.get("jobs", []), *found_jobs])
    return {
        "jobs": all_jobs,
        "search_history": [*history, *completed_searches],
        "search_attempt": state.get("search_attempt", 0) + 1,
        "status": "fetch_complete",
        "validation_errors": [],
    }
