from collections.abc import Callable
from typing import Literal

from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import Checkpointer

from nodes.analysis import analyze_market_node
from nodes.checking import check_postings_node
from nodes.clarification import clarification_node
from nodes.fetching import fetch_jobs_node
from nodes.intake import intake_node
from nodes.planning import plan_search_node, retry_search_node
from nodes.reporting import generate_brief_node
from state import ScoutState


def _add_intake_nodes(
    builder: StateGraph,
    intake_router: Callable[[ScoutState], str],
) -> None:
    builder.add_node("intake_node", intake_node)
    builder.add_node("clarification_node", clarification_node)
    builder.add_edge(START, "intake_node")
    builder.add_conditional_edges("intake_node", intake_router)
    builder.add_conditional_edges(
        "clarification_node", route_after_clarification
    )


def route_after_intake(
    state: ScoutState,
) -> Literal["clarification_node", "plan_search_node", "__end__"]:
    status = state.get("status")
    if status == "clarification_required":
        return "clarification_node"
    if status == "request_validated":
        return "plan_search_node"
    return END


def route_after_intake_only(
    state: ScoutState,
) -> Literal["clarification_node", "__end__"]:
    if state.get("status") == "clarification_required":
        return "clarification_node"
    return END


def route_after_clarification(
    state: ScoutState,
) -> Literal["intake_node", "__end__"]:
    if state.get("status") == "clarification_received":
        return "intake_node"
    return END


def route_after_plan(
    state: ScoutState,
) -> Literal["fetch_jobs_node", "__end__"]:
    if state.get("status") == "search_planned":
        return "fetch_jobs_node"
    return END


def route_after_fetch(
    state: ScoutState,
) -> Literal["check_postings_node", "__end__"]:
    if state.get("status") == "fetch_complete":
        return "check_postings_node"
    return END


def route_after_check(
    state: ScoutState,
) -> Literal["retry_search_node", "analyze_market_node", "__end__"]:
    status = state.get("status")
    if status == "insufficient_postings":
        return "retry_search_node"
    if status in {"sufficient_postings", "analysis_ready_limited"}:
        return "analyze_market_node"
    return END


def route_after_retry(
    state: ScoutState,
) -> Literal["fetch_jobs_node", "analyze_market_node", "__end__"]:
    status = state.get("status")
    if status == "retry_planned":
        return "fetch_jobs_node"
    if status == "analysis_ready_limited":
        return "analyze_market_node"
    return END


def route_after_analysis(
    state: ScoutState,
) -> Literal["generate_brief_node", "__end__"]:
    if state.get("status") == "analysis_complete":
        return "generate_brief_node"
    return END


def build_intake_graph(checkpointer: Checkpointer | None = None):
    """Build the Phase 1 intake and clarification graph for focused tests."""
    builder = StateGraph(ScoutState)
    _add_intake_nodes(builder, route_after_intake_only)
    return builder.compile(
        checkpointer=checkpointer if checkpointer is not None else MemorySaver()
    )


def build_graph(checkpointer: Checkpointer | None = None):
    """Build the full LangGraph flow through report generation."""
    builder = StateGraph(ScoutState)
    _add_intake_nodes(builder, route_after_intake)
    builder.add_node("plan_search_node", plan_search_node)
    builder.add_node("fetch_jobs_node", fetch_jobs_node)
    builder.add_node("check_postings_node", check_postings_node)
    builder.add_node("retry_search_node", retry_search_node)
    builder.add_node("analyze_market_node", analyze_market_node)
    builder.add_node("generate_brief_node", generate_brief_node)
    builder.add_conditional_edges("plan_search_node", route_after_plan)
    builder.add_conditional_edges("fetch_jobs_node", route_after_fetch)
    builder.add_conditional_edges("check_postings_node", route_after_check)
    builder.add_conditional_edges("retry_search_node", route_after_retry)
    builder.add_conditional_edges("analyze_market_node", route_after_analysis)
    builder.add_edge("generate_brief_node", END)
    return builder.compile(
        checkpointer=checkpointer if checkpointer is not None else MemorySaver()
    )


graph = build_graph()
