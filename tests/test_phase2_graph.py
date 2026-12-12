import json
from types import SimpleNamespace

from graph import build_graph
from schemas.report import MarketSummaryDraft
from schemas.search import SearchPlan


class FakePlanExecutor:
    def __init__(self, plans: list[SearchPlan]) -> None:
        self.plans = plans

    def invoke(self, _messages):
        if self.plans:
            return self.plans.pop(0)
        return MarketSummaryDraft(
            summary=(
                "The collected sample contains three postings for analyst "
                "searches in Bengaluru. Candidate supply and time-to-fill were "
                "not measured."
            )
        )


class FakeToolExecutor:
    def __init__(self, queries: list[str]) -> None:
        self.queries = queries

    def invoke(self, messages):
        context = json.loads(messages[1].content)
        used = {
            item["query"].casefold()
            for item in context["previously_searched_queries"]
        }
        query = next(
            item
            for item in context["search_plan"]["title_variations"]
            if item.casefold() not in used
        )
        self.queries.append(query)
        return SimpleNamespace(
            tool_calls=[
                {
                    "name": "search_adzuna_jobs",
                    "args": {
                        "query": query,
                        "location": "ignored by fetch node",
                        "country_code": "us",
                    },
                    "id": f"call-{len(self.queries)}",
                }
            ]
        )


class FakeModel:
    def __init__(self, plans: list[SearchPlan], queries: list[str]) -> None:
        self.plan_executor = FakePlanExecutor(plans)
        self.tool_executor = FakeToolExecutor(queries)

    def with_structured_output(self, _schema):
        return self.plan_executor

    def bind_tools(self, _tools):
        return self.tool_executor


class FakeJobsTool:
    name = "search_adzuna_jobs"

    def __init__(self) -> None:
        self.calls = 0

    def invoke(self, arguments):
        self.calls += 1
        return [
            {
                "id": arguments["query"],
                "source": "Adzuna",
                "country_code": arguments["country_code"],
                "title": arguments["query"],
                "company": f"Company {self.calls}",
                "location": arguments["location"],
                "description": "Python and SQL",
                "salary_min": None,
                "salary_max": None,
            }
        ]


def test_full_graph_broadens_search_at_most_twice(monkeypatch) -> None:
    queries: list[str] = []
    plans = [
        SearchPlan(
            title_variations=["Data Analyst"], location="Bengaluru", country_code="in"
        ),
        SearchPlan(
            title_variations=["Business Analyst"], location="Bengaluru", country_code="us"
        ),
        SearchPlan(
            title_variations=["BI Analyst"], location="Bengaluru", country_code="us"
        ),
    ]
    fake_model = FakeModel(plans, queries)
    fake_tool = FakeJobsTool()
    monkeypatch.setattr("nodes.planning.get_chat_model", lambda: fake_model)
    monkeypatch.setattr("nodes.fetching.get_chat_model", lambda: fake_model)
    monkeypatch.setattr("nodes.reporting.get_chat_model", lambda: fake_model)
    monkeypatch.setattr("nodes.fetching.search_adzuna_jobs", fake_tool)

    result = build_graph().invoke(
        {
            "request": {
                "job_role": "Data Analyst",
                "location": "Bengaluru",
                "experience_level": "mid-level",
                "work_mode": "hybrid",
                "currency": "INR",
            }
        },
        config={"configurable": {"thread_id": "phase2-retry-test"}},
    )

    assert result["status"] == "report_complete", result
    assert result["retry_count"] == 2
    assert len(queries) == 3
    assert fake_tool.calls == 3
    assert result["market_analysis"]["postings_analyzed"] == 3
    assert result["market_analysis"]["batch_count"] == 1
    assert result["warnings"]
    assert result["report_json"]
    assert result["report_markdown"]
