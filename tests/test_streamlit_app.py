from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace

from langgraph.types import Command
from streamlit.testing.v1 import AppTest

import graph as graph_module
from schemas.report import (
    CompensationSummary,
    ConfidenceLevel,
    EvidenceInsight,
    HiringOutlook,
    HiringOutlookLabel,
    MarketReport,
    Recommendations,
    RunNotes,
    SkillRecommendation,
)


APP_PATH = Path(__file__).resolve().parents[1] / "app.py"


def _completed_result() -> dict[str, object]:
    report = MarketReport(
        generated_at=datetime(2026, 12, 12, tzinfo=timezone.utc),
        request={
            "job_role": "Data Analyst",
            "location": "Bengaluru",
            "experience_level": "mid-level",
            "work_mode": "hybrid",
        },
        summary=(
            "One posting was retrieved for this sample role. "
            "Salary was not disclosed."
        ),
        insights=[
            EvidenceInsight(
                dimension="Demand",
                title="Posting volume",
                finding="One unique posting was collected.",
                evidence_count=1,
                confidence=ConfidenceLevel.LOW,
                evidence_posting_ids=["job-1"],
            )
        ],
        compensation=CompensationSummary(
            disclosed_postings=0,
            comparable_postings=0,
            unstandardized_postings=0,
            disclosure_percentage=0,
            salary_statistics=[],
            assumptions=[],
        ),
        recommendations=Recommendations(
            suggested_job_title="Data Analyst",
            top_skills=[SkillRecommendation(skill="Python", evidence_count=1)],
        ),
        hiring_outlook=HiringOutlook(
            label=HiringOutlookLabel.COMPETITIVE,
            reasoning=(
                "The posting shows demand in this sample; candidate supply "
                "and time-to-fill were not measured."
            ),
            confidence=ConfidenceLevel.LOW,
        ),
        run_notes=RunNotes(
            questions_asked=[],
            answers_received={},
            postings_analyzed=1,
            assumptions=[],
        ),
        evidence=[
            {
                "posting_id": "job-1",
                "title": "Data Analyst",
                "company": "Example Co",
                "location": "Bengaluru",
                "url": "https://example.test/jobs/1",
            }
        ],
    )
    return {
        "status": "report_complete",
        "report_json": report.model_dump_json(),
        "report_markdown": "# Market Pulse",
        "market_analysis": {
            "skills": [
                {
                    "skill": "Python",
                    "evidence_count": 1,
                    "evidence_posting_ids": ["job-1"],
                }
            ]
        },
        "warnings": [],
    }


class FakeGraph:
    def __init__(self, ambiguous: bool) -> None:
        self.ambiguous = ambiguous
        self.calls: list[tuple[object, dict[str, object]]] = []

    def invoke(self, graph_input, config):
        self.calls.append((graph_input, config))
        if self.ambiguous and not isinstance(graph_input, Command):
            return {
                "status": "clarification_required",
                "__interrupt__": [
                    SimpleNamespace(
                        value={
                            "questions": [
                                {
                                    "field": "experience_level",
                                    "prompt": "What experience level?",
                                }
                            ],
                            "request": {"job_role": "Engineer", "location": "Texas"},
                        }
                    )
                ],
            }
        return _completed_result()


def _fill_request(app: AppTest, role: str, location: str) -> None:
    app.text_input[0].set_value(role)
    app.text_input[1].set_value(location)
    app.text_input[2].set_value("Mid-level")
    app.selectbox[0].select("Hybrid")


def test_streamlit_clear_request_displays_report_and_downloads(monkeypatch) -> None:
    fake_graph = FakeGraph(ambiguous=False)
    monkeypatch.setattr(graph_module, "graph", fake_graph)

    app = AppTest.from_file(str(APP_PATH), default_timeout=15).run()
    _fill_request(app, "Data Analyst", "Bengaluru")
    app.button[0].click().run()

    assert not app.exception
    assert len(fake_graph.calls) == 1
    assert not isinstance(fake_graph.calls[0][0], Command)
    assert any(
        "Data Analyst" in item.value and "Bengaluru" in item.value
        for item in app.header
    )
    assert len(app.get("download_button")) == 2


def test_streamlit_interrupt_resumes_on_same_thread(monkeypatch) -> None:
    fake_graph = FakeGraph(ambiguous=True)
    monkeypatch.setattr(graph_module, "graph", fake_graph)

    app = AppTest.from_file(str(APP_PATH), default_timeout=15).run()
    _fill_request(app, "Engineer", "Texas")
    app.button[0].click().run()

    assert not app.exception
    assert any(
        item.label == "What experience level?" for item in app.text_input
    )
    clarification_input = next(
        item
        for item in app.text_input
        if item.key == "clarification_0_experience_level"
    )
    clarification_input.set_value("Senior")
    app.button[1].click().run()

    assert not app.exception
    assert len(fake_graph.calls) == 2
    initial_config = fake_graph.calls[0][1]
    resumed_input, resumed_config = fake_graph.calls[1]
    assert resumed_config == initial_config
    assert isinstance(resumed_input, Command)
    assert resumed_input.resume == {"experience_level": "Senior"}
    assert len(app.get("download_button")) == 2
