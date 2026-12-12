import json

from langchain_core.exceptions import LangChainException

from nodes.analysis import analyze_postings
from nodes.reporting import _make_insights, generate_brief_node
from schemas.report import HiringOutlookLabel, MarketReport


class FakeSummaryModel:
    def invoke(self, _messages):
        return {
            "summary": (
                "The collected sample includes 20 Data Analyst postings in "
                "Bengaluru. Salary comparisons are unavailable because salary "
                "periods were not provided."
            )
        }


class FakeChatModel:
    def with_structured_output(self, _schema):
        return FakeSummaryModel()


def test_report_has_json_markdown_and_traceable_compensation(monkeypatch) -> None:
    postings = [
        {
            "id": f"job-{index}",
            "evidence_id": f"adzuna:in:job-{index}",
            "title": "Data Analyst",
            "company": f"Company {index}",
            "location": "Bengaluru",
            "url": f"https://example.test/jobs/{index}",
            "description": "SQL and Power BI",
            "salary_min": 60000 if index == 0 else None,
            "salary_max": 80000 if index == 0 else None,
            "salary_currency": "INR",
            "salary_period": None,
        }
        for index in range(20)
    ]
    analysis = analyze_postings(postings, requested_currency="INR")
    monkeypatch.setattr(
        "nodes.reporting.get_chat_model", lambda: FakeChatModel()
    )
    result = generate_brief_node(
        {
            "validated_request": {
                "job_role": "Data Analyst",
                "location": "Bengaluru",
                "experience_level": "mid-level",
                "work_mode": "hybrid",
                "currency": "INR",
            },
            "market_analysis": analysis,
            "jobs": postings,
            "questions_asked": [
                {"field": "experience_level", "prompt": "Which experience level?"}
            ],
            "clarification_answers": {"experience_level": "mid-level"},
        }
    )

    report = MarketReport.model_validate_json(result["report_json"])
    assert result["status"] == "report_complete"
    assert report.compensation.disclosed_postings == 1
    assert report.compensation.comparable_postings == 0
    salary_stats = report.compensation.salary_statistics[0]
    assert salary_stats.currency == "INR"
    assert salary_stats.minimum is None
    assert salary_stats.maximum is None
    assert salary_stats.median is None
    assert salary_stats.middle_50_percent_minimum is None
    assert salary_stats.middle_50_percent_maximum is None
    assert report.recommendations.suggested_salary_band is None
    assert report.run_notes.questions_asked == ["Which experience level?"]
    assert report.run_notes.answers_received["experience_level"] == "mid-level"
    assert report.hiring_outlook.label == HiringOutlookLabel.COMPETITIVE
    assert "adzuna:in:job-0" in result["report_markdown"]
    assert json.loads(result["report_json"])["evidence"]


def test_report_node_surfaces_llm_provider_error(monkeypatch) -> None:
    class FailedSummaryModel:
        def invoke(self, _messages):
            raise LangChainException("provider unavailable")

    class FailedChatModel:
        def with_structured_output(self, _schema):
            return FailedSummaryModel()

    monkeypatch.setattr(
        "nodes.reporting.get_chat_model", lambda: FailedChatModel()
    )
    result = generate_brief_node(
        {
            "validated_request": {},
            "market_analysis": analyze_postings([]),
            "jobs": [],
        }
    )

    assert result["status"] == "error"
    assert "provider unavailable" in result["validation_errors"][0]


def test_singleton_title_is_not_described_as_dominating_the_sample() -> None:
    insights = _make_insights(
        {
            "demand": {
                "top_titles": [
                    {"title": "Data Analyst", "evidence_count": 1},
                    {"title": "BI Analyst", "evidence_count": 1},
                ]
            },
            "skills": [],
            "compensation": {"disclosed_postings": 0},
        },
        [
            {"evidence_id": "job-1", "title": "Data Analyst"},
            {"evidence_id": "job-2", "title": "BI Analyst"},
        ],
        "Analyst",
        "Bengaluru",
    )

    title_insight = insights[1]
    assert title_insight.title == "Title mix is diverse"
    assert "No exact title repeats" in title_insight.finding
