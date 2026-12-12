import json
from datetime import datetime, timezone
from typing import Any

from langchain_core.exceptions import LangChainException, OutputParserException
from langchain_core.messages import HumanMessage, SystemMessage
from pydantic import ValidationError

from llm import LLMConfigurationError, get_chat_model
from prompts.report_prompt import REPORT_SUMMARY_SYSTEM_PROMPT
from schemas.report import (
    CompensationSummary,
    ConfidenceLevel,
    EvidenceInsight,
    HiringOutlook,
    HiringOutlookLabel,
    MarketReport,
    MarketSummaryDraft,
    PostingEvidence,
    Recommendations,
    RunNotes,
    SalaryStatistics,
    SkillRecommendation,
    SuggestedSalaryBand,
)
from state import ScoutState
from utils.salary import salary_is_disclosed


def _confidence(evidence_count: int) -> ConfidenceLevel:
    if evidence_count >= 50:
        return ConfidenceLevel.HIGH
    if evidence_count >= 20:
        return ConfidenceLevel.MEDIUM
    return ConfidenceLevel.LOW


def _number_or_none(value: object) -> float | None:
    return float(value) if isinstance(value, (int, float)) else None


def _display_number(value: float | None) -> str:
    return f"{value:,.2f}" if value is not None else "Not available"


def _display_range(minimum: float | None, maximum: float | None) -> str:
    if minimum is None and maximum is None:
        return "Not available"
    return f"{_display_number(minimum)}–{_display_number(maximum)}"


def _posting_id(posting: dict[str, Any]) -> str:
    return str(posting.get("evidence_id") or posting.get("id") or "")


def _salary_statistics(
    compensation: dict[str, Any],
    postings: list[dict[str, Any]],
) -> list[SalaryStatistics]:
    groups: list[SalaryStatistics] = []
    for group in compensation.get("groups", []):
        middle = group.get("middle_50_percent") or {}
        groups.append(
            SalaryStatistics(
                currency=str(group["currency"]),
                period=str(group.get("period") or "annualized"),
                postings_with_comparable_salary=int(
                    group.get("postings_with_comparable_salary", 0)
                ),
                minimum=_number_or_none(group.get("minimum")),
                maximum=_number_or_none(group.get("maximum")),
                median=_number_or_none(group.get("median")),
                middle_50_percent_minimum=_number_or_none(
                    middle.get("minimum")
                ),
                middle_50_percent_maximum=_number_or_none(
                    middle.get("maximum")
                ),
                median_basis=str(group.get("median_basis") or ""),
                evidence_posting_ids=[
                    str(item) for item in group.get("evidence_posting_ids", [])
                ],
            )
        )

    comparable_currencies = {group.currency for group in groups}
    unstandardized_by_currency: dict[str, list[str]] = {}
    for posting in postings:
        currency = str(posting.get("salary_currency") or "").strip().upper()
        if (
            salary_is_disclosed(posting)
            and len(currency) == 3
            and currency.isalpha()
            and currency not in comparable_currencies
        ):
            unstandardized_by_currency.setdefault(currency, []).append(
                _posting_id(posting)
            )
    for currency, evidence_ids in sorted(unstandardized_by_currency.items()):
        groups.append(
            SalaryStatistics(
                currency=currency,
                period="not comparable",
                postings_with_comparable_salary=0,
                median_basis=(
                    "Not calculated because the source did not provide an "
                    "explicit supported pay period."
                ),
                evidence_posting_ids=[
                    evidence_id for evidence_id in evidence_ids if evidence_id
                ],
            )
        )
    return groups


def _salary_recommendation(
    statistics: list[SalaryStatistics],
    requested_currency: str | None,
    disclosed_postings: int,
) -> tuple[SuggestedSalaryBand | None, str | None]:
    if requested_currency:
        matching = [
            item
            for item in statistics
            if item.currency == requested_currency.upper()
        ]
    elif len(statistics) == 1:
        matching = statistics
    else:
        matching = []

    if matching:
        selected = matching[0]
        if (
            selected.middle_50_percent_minimum is not None
            and selected.middle_50_percent_maximum is not None
        ):
            return (
                SuggestedSalaryBand(
                    minimum=selected.middle_50_percent_minimum,
                    maximum=selected.middle_50_percent_maximum,
                    currency=selected.currency,
                    period=selected.period,
                    basis="Middle 50% of comparable salary observations in the sample.",
                ),
                None,
            )

    if requested_currency and any(
        item.currency != requested_currency.upper() for item in statistics
    ):
        return (
            None,
            "No comparable salary band is available in the requested currency; "
            "currency conversion was not applied.",
        )
    if disclosed_postings == 0:
        return (
            None,
            "No salary band is available because none of the collected postings "
            "disclosed salary.",
        )
    return (
        None,
        "No comparable salary band is available because the collected salary "
        "disclosures lack a supported currency or explicit pay period.",
    )


def _make_insights(
    analysis: dict[str, Any],
    postings: list[dict[str, Any]],
    role: str,
    location: str,
) -> list[EvidenceInsight]:
    insights: list[EvidenceInsight] = []
    all_ids = [_posting_id(posting) for posting in postings if _posting_id(posting)]
    posting_count = len(postings)
    insights.append(
        EvidenceInsight(
            dimension="Demand and volume",
            title="Retrieved posting volume",
            finding=(
                f"The collected Adzuna sample contains {posting_count} unique "
                f"postings for {role} searches in {location}."
            ),
            evidence_count=posting_count,
            confidence=_confidence(posting_count),
            evidence_posting_ids=all_ids,
        )
    )

    titles = analysis.get("demand", {}).get("top_titles", [])
    if titles:
        top_title = titles[0]
        title = str(top_title["title"])
        title_count = int(top_title["evidence_count"])
        matched_ids = [
            _posting_id(posting)
            for posting in postings
            if str(posting.get("title") or "").strip() == title
            and _posting_id(posting)
        ]
        insights.append(
            EvidenceInsight(
                dimension="Demand and volume",
                title=(
                    "Title mix is diverse"
                    if title_count == 1 and len(titles) > 1
                    else "Most frequent exact title"
                ),
                finding=(
                    (
                        f"No exact title repeats in the collected sample. "
                        f"'{title}' is one of the titles seen once; treat the "
                        "title mix as diverse."
                    )
                    if title_count == 1 and len(titles) > 1
                    else (
                        f"'{title}' appears in {title_count} of {posting_count} "
                        "collected postings."
                    )
                ),
                evidence_count=title_count,
                confidence=_confidence(title_count),
                evidence_posting_ids=matched_ids,
            )
        )

    skills = analysis.get("skills", [])
    if skills:
        leading_skills = ", ".join(
            f"{item['skill']} ({item['evidence_count']})"
            for item in skills[:5]
        )
        skill_ids = sorted(
            {
                str(evidence_id)
                for item in skills[:5]
                for evidence_id in item.get("evidence_posting_ids", [])
            }
        )
        skill_count = len(skill_ids)
        insights.append(
            EvidenceInsight(
                dimension="Skills",
                title="Most frequently observed skills",
                finding=(
                    f"Leading normalized skills in the sample are: "
                    f"{leading_skills}. Each count represents a distinct posting."
                ),
                evidence_count=skill_count,
                confidence=_confidence(skill_count),
                evidence_posting_ids=skill_ids,
            )
        )

    compensation = analysis.get("compensation", {})
    disclosed_ids = [
        _posting_id(posting)
        for posting in postings
        if _posting_id(posting)
        and (
            isinstance(posting.get("salary_min"), (int, float))
            or isinstance(posting.get("salary_max"), (int, float))
        )
    ]
    disclosed = int(compensation.get("disclosed_postings", len(disclosed_ids)))
    comparable = int(compensation.get("comparable_postings", 0))
    percentage = compensation.get("disclosure_percentage")
    if disclosed:
        if comparable:
            finding = (
                f"{disclosed} of {posting_count} postings ({percentage}%) disclose "
                f"salary; {comparable} have comparable, period-normalized data."
            )
        else:
            finding = (
                f"{disclosed} of {posting_count} postings ({percentage}%) disclose "
                "salary, but none include enough pay-period information for "
                "comparable statistics."
            )
        insights.append(
            EvidenceInsight(
                dimension="Compensation",
                title="Salary disclosure",
                finding=finding,
                evidence_count=disclosed,
                confidence=_confidence(comparable),
                evidence_posting_ids=disclosed_ids,
            )
        )

    return insights


def _render_markdown(report: MarketReport) -> str:
    lines = [
        f"# {report.report_title}",
        "",
        f"*Generated: {report.generated_at.isoformat()}*",
        "",
        "## Hiring request",
        "",
        f"- **Role:** {report.request.job_role or 'Not specified'}",
        f"- **Location:** {report.request.location or 'Not specified'}",
        f"- **Experience:** {report.request.experience_level or 'Not specified'}",
        f"- **Work mode:** {report.request.work_mode or 'Not specified'}",
        f"- **Requested currency:** {report.request.currency or 'Not specified'}",
        "",
        "## Market summary",
        "",
        report.summary,
        "",
        "## Insights",
        "",
    ]
    for insight in report.insights:
        lines.extend(
            [
                f"### {insight.title} ({insight.dimension})",
                "",
                insight.finding,
                "",
                f"- **Evidence count:** {insight.evidence_count}",
                f"- **Confidence:** {insight.confidence.value}",
                "- **Evidence posting IDs:** "
                + (
                    ", ".join(f"`{item}`" for item in insight.evidence_posting_ids)
                    if insight.evidence_posting_ids
                    else "None"
                ),
                "",
            ]
        )

    lines.extend(["## Compensation", ""])
    disclosure_rate = (
        f"{report.compensation.disclosure_percentage:.1f}%"
        if report.compensation.disclosure_percentage is not None
        else "not available"
    )
    lines.append(
        f"- **Salary disclosure:** {report.compensation.disclosed_postings} of "
        f"{report.run_notes.postings_analyzed} postings "
        f"({disclosure_rate})"
    )
    lines.append(
        f"- **Comparable salary postings:** {report.compensation.comparable_postings}"
    )
    for stats in report.compensation.salary_statistics:
        lines.extend(
            [
                "",
                f"### {stats.currency} {stats.period}",
                "",
                f"- **Minimum:** {_display_number(stats.minimum)}",
                f"- **Maximum:** {_display_number(stats.maximum)}",
                f"- **Median:** {_display_number(stats.median)}",
                f"- **Middle 50% range:** "
                f"{_display_range(stats.middle_50_percent_minimum, stats.middle_50_percent_maximum)}",
                f"- **Evidence count:** {stats.postings_with_comparable_salary}",
                "- **Evidence posting IDs:** "
                + ", ".join(f"`{item}`" for item in stats.evidence_posting_ids),
            ]
        )
    if not report.compensation.salary_statistics:
        lines.append("- Comparable salary statistics are unavailable.")
    if report.compensation.assumptions:
        lines.extend(["", "**Compensation assumptions**"])
        lines.extend(f"- {item}" for item in report.compensation.assumptions)
    lines.extend(["", "## Recommendations", ""])
    lines.append(
        f"- **Suggested job title:** "
        f"{report.recommendations.suggested_job_title or 'Insufficient posting evidence'}"
    )
    if report.recommendations.suggested_salary_band:
        band = report.recommendations.suggested_salary_band
        lines.append(
            f"- **Suggested salary band:** {band.currency} {band.minimum:,.0f}–"
            f"{band.maximum:,.0f} ({band.period})"
        )
        lines.append(f"- **Salary band basis:** {band.basis}")
    else:
        lines.append(
            f"- **Suggested salary band:** Not available. "
            f"{report.recommendations.salary_band_limitation}"
        )
    lines.append(
        "- **Top skills to consider:** "
        + (
            ", ".join(
                f"{item.skill} ({item.evidence_count} postings)"
                for item in report.recommendations.top_skills
            )
            if report.recommendations.top_skills
            else "No skills were detected in the collected posting text."
        )
    )
    lines.extend(
        [
            "",
            "## Hiring outlook",
            "",
            f"**{report.hiring_outlook.label.value}** — "
            f"{report.hiring_outlook.reasoning}",
            "",
            f"Confidence: **{report.hiring_outlook.confidence.value}**",
            "",
            "## Run notes",
            "",
            f"- **Postings analyzed:** {report.run_notes.postings_analyzed}",
            "- **Questions asked:**",
        ]
    )
    if report.run_notes.questions_asked:
        lines.extend(f"  - {item}" for item in report.run_notes.questions_asked)
    else:
        lines.append("  - None")
    lines.append("- **Answers received:**")
    if report.run_notes.answers_received:
        lines.extend(
            f"  - **{key}:** {value}"
            for key, value in report.run_notes.answers_received.items()
        )
    else:
        lines.append("  - None")
    lines.append("- **Assumptions and limitations:**")
    if report.run_notes.assumptions:
        lines.extend(f"  - {item}" for item in report.run_notes.assumptions)
    else:
        lines.append("  - None")
    lines.extend(["", "## Posting evidence", ""])
    for source in report.evidence:
        description = (
            f"`{source.posting_id}` — {source.title or 'Untitled'}"
            f"{' at ' + source.company if source.company else ''}"
            f"{' (' + source.location + ')' if source.location else ''}"
        )
        if source.url:
            description += f" — [source]({source.url})"
        lines.append(f"- {description}")
    if not report.evidence:
        lines.append("No postings were available.")
    return "\n".join(lines).strip() + "\n"


def generate_brief_node(state: ScoutState) -> dict[str, object]:
    analysis = state.get("market_analysis", {})
    postings = state.get("jobs", [])
    request_data = state.get("validated_request", {})
    role = str(request_data.get("job_role") or "requested role")
    location = str(request_data.get("location") or "requested location")
    compensation_data = analysis.get("compensation", {})
    salary_statistics = _salary_statistics(compensation_data, postings)
    suggested_salary, salary_limitation = _salary_recommendation(
        salary_statistics,
        request_data.get("currency"),
        int(compensation_data.get("disclosed_postings", 0)),
    )
    skills = analysis.get("skills", [])
    top_titles = analysis.get("demand", {}).get("top_titles", [])
    evidence_facts = {
        "request": request_data,
        "postings_analyzed": analysis.get("postings_analyzed", len(postings)),
        "demand": analysis.get("demand", {}),
        "skills": skills[:5],
        "compensation": compensation_data,
        "warnings": state.get("warnings", []),
        "instruction": (
            "Describe only this collected sample. Candidate supply and time-to-fill "
            "were not measured. Do not infer either from posting volume."
        ),
    }

    try:
        model = get_chat_model().with_structured_output(MarketSummaryDraft)
        draft = model.invoke(
            [
                SystemMessage(content=REPORT_SUMMARY_SYSTEM_PROMPT),
                HumanMessage(
                    content=json.dumps(evidence_facts, ensure_ascii=False)
                ),
            ]
        )
        if not isinstance(draft, MarketSummaryDraft):
            draft = MarketSummaryDraft.model_validate(draft)
    except LLMConfigurationError as error:
        return {"status": "error", "validation_errors": [str(error)]}
    except (ValidationError, OutputParserException, ValueError) as error:
        return {
            "status": "error",
            "validation_errors": [
                f"Could not create a valid report summary: {error}"
            ],
        }
    except LangChainException as error:
        return {
            "status": "error",
            "validation_errors": [f"LLM report generation failed: {error}"],
        }

    analysis_notes = list(analysis.get("analysis_notes", []))
    assumptions = list(compensation_data.get("assumptions", []))
    assumptions.extend(analysis_notes)
    assumptions.extend(str(item) for item in state.get("warnings", []))
    assumptions.append(
        "The hiring outlook is provisional because candidate supply and time-to-fill "
        "were not measured in the collected job postings."
    )

    asked_questions = [
        str(item.get("prompt", ""))
        for item in state.get("questions_asked", [])
        if item.get("prompt")
    ]
    answers = {
        str(key): str(value)
        for key, value in state.get("clarification_answers", {}).items()
        if value is not None and str(value).strip()
    }
    report = MarketReport(
        generated_at=datetime.now(timezone.utc),
        request=request_data,
        summary=draft.summary,
        insights=_make_insights(analysis, postings, role, location),
        compensation=CompensationSummary(
            disclosed_postings=int(
                compensation_data.get("disclosed_postings", 0)
            ),
            comparable_postings=int(
                compensation_data.get("comparable_postings", 0)
            ),
            unstandardized_postings=int(
                compensation_data.get("unstandardized_postings", 0)
            ),
            disclosure_percentage=_number_or_none(
                compensation_data.get("disclosure_percentage")
            ),
            requested_currency=request_data.get("currency"),
            salary_statistics=salary_statistics,
            assumptions=[
                str(item)
                for item in compensation_data.get("assumptions", [])
            ],
        ),
        recommendations=Recommendations(
            suggested_job_title=(
                str(top_titles[0]["title"]) if top_titles else None
            ),
            suggested_salary_band=suggested_salary,
            salary_band_limitation=salary_limitation,
            top_skills=[
                SkillRecommendation(
                    skill=str(item["skill"]),
                    evidence_count=int(item["evidence_count"]),
                )
                for item in skills[:5]
            ],
        ),
        hiring_outlook=HiringOutlook(
            label=HiringOutlookLabel.COMPETITIVE,
            reasoning=(
                "The postings show demand in this sample, but candidate supply "
                "and time-to-fill were not measured; treat this neutral outlook "
                "as provisional."
            ),
            confidence=ConfidenceLevel.LOW,
        ),
        run_notes=RunNotes(
            questions_asked=asked_questions,
            answers_received=answers,
            postings_analyzed=int(
                analysis.get("postings_analyzed", len(postings))
            ),
            assumptions=list(dict.fromkeys(assumptions)),
        ),
        evidence=[
            PostingEvidence(
                posting_id=_posting_id(posting),
                title=str(posting.get("title") or "Untitled"),
                company=str(posting.get("company") or "") or None,
                location=str(posting.get("location") or "") or None,
                posted_at=str(posting.get("created") or "") or None,
                url=str(posting.get("url") or "") or None,
            )
            for posting in postings
            if _posting_id(posting)
        ],
    )
    report_json = report.model_dump_json(indent=2)
    report_markdown = _render_markdown(report)
    return {
        "report_json": report_json,
        "report_markdown": report_markdown,
        "status": "report_complete",
        "validation_errors": [],
    }
