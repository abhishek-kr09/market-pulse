from datetime import timezone
from uuid import uuid4

import streamlit as st
from langchain_core.exceptions import LangChainException
from langgraph.types import Command

from graph import graph
from schemas.report import MarketReport
from utils.dashboard_metrics import top_employer_postings, top_skill_postings


st.set_page_config(page_title="Market Pulse", page_icon="📊", layout="wide")
st.title("Market Pulse")
st.caption("Talent Market Scout · Evidence-backed hiring market reports")

if "scout_result" not in st.session_state:
    st.session_state.scout_result = None
if "active_thread_id" not in st.session_state:
    st.session_state.active_thread_id = None
if "pending_interrupt" not in st.session_state:
    st.session_state.pending_interrupt = None


def _config(thread_id: str) -> dict[str, dict[str, str]]:
    return {"configurable": {"thread_id": thread_id}}


def _save_result(result: dict[str, object]) -> None:
    st.session_state.scout_result = result
    interrupts = result.get("__interrupt__", [])
    st.session_state.pending_interrupt = (
        interrupts[0].value if interrupts else None
    )


def _invoke_graph(
    input_value: dict[str, object] | Command,
    config: dict[str, dict[str, str]],
) -> dict[str, object]:
    with st.spinner(
        "Building your report: planning searches, collecting postings, and analyzing evidence..."
    ):
        return graph.invoke(input_value, config=config)


def _format_salary(value: float | None) -> str:
    return f"{value:,.2f}" if value is not None else "Not available"


with st.container(border=True):
    st.subheader("Hiring request")
    st.caption(
        "Add the role and location. We’ll ask for any essential details that "
        "need clarification."
    )
    with st.form("hiring_request"):
        first_row = st.columns(2)
        role = first_row[0].text_input(
            "Job role", placeholder="e.g. Data Analyst"
        )
        location = first_row[1].text_input(
            "Location", placeholder="e.g. Bengaluru"
        )
        second_row = st.columns(3)
        experience = second_row[0].text_input(
            "Experience level", placeholder="e.g. Mid-level"
        )
        work_mode = second_row[1].selectbox(
            "Work mode",
            options=["", "Remote", "Hybrid", "On-site"],
            index=0,
        )
        currency = second_row[2].text_input(
            "Salary currency (optional)", placeholder="e.g. INR"
        )
        submitted = st.form_submit_button(
            "Generate market report",
            type="primary",
            use_container_width=True,
        )

if submitted:
    thread_id = str(uuid4())
    st.session_state.active_thread_id = thread_id
    st.session_state.pending_interrupt = None
    st.session_state.scout_result = None
    request = {
        "job_role": role,
        "location": location,
        "experience_level": experience,
        "work_mode": work_mode,
        "currency": currency,
    }
    try:
        _save_result(
            _invoke_graph(
                {"request": request},
                config=_config(thread_id),
            )
        )
    except (LangChainException, ValueError, RuntimeError) as error:
        st.error(f"The market scout run failed: {error}")

pending = st.session_state.pending_interrupt
if pending and st.session_state.active_thread_id:
    st.warning("A few details are needed before the search can continue.")
    questions = pending.get("questions", [])
    current_request = pending.get("request", {})
    with st.container(border=True):
        with st.form("clarification_answers"):
            answers: dict[str, str] = {}
            for index, question in enumerate(questions):
                field = question["field"]
                answers[field] = st.text_input(
                    question["prompt"],
                    value=str(current_request.get(field) or ""),
                    key=f"clarification_{index}_{field}",
                )
            resumed = st.form_submit_button(
                "Continue to market search",
                type="primary",
                use_container_width=True,
            )
    if resumed:
        try:
            _save_result(
                _invoke_graph(
                    Command(resume=answers),
                    config=_config(st.session_state.active_thread_id),
                )
            )
            st.rerun()
        except (LangChainException, ValueError, RuntimeError) as error:
            st.error(f"Could not resume clarification: {error}")

result = st.session_state.scout_result
if result:
    if result.get("status") == "error":
        st.error("The market scout could not complete this request.")
        for message in result.get("validation_errors", []):
            st.write(f"- {message}")

    if result.get("status") == "report_complete":
        report = MarketReport.model_validate_json(result["report_json"])
        evidence_by_id = {
            item.posting_id: item
            for item in report.evidence
            if item.posting_id.strip()
        }
        analyzed_count = report.run_notes.postings_analyzed
        evidence_count = len(evidence_by_id)
        if evidence_count != analyzed_count or len(evidence_by_id) != len(report.evidence):
            st.warning(
                "The report's posting total differs from its unique evidence "
                f"IDs ({analyzed_count} analyzed; {evidence_count} traceable). "
                "Counts below use the report evidence."
            )

        market_analysis = result.get("market_analysis")
        if isinstance(market_analysis, dict):
            skill_rows, skill_warnings = top_skill_postings(
                market_analysis,
                report.evidence,
                report.recommendations.top_skills,
            )
        else:
            skill_rows, skill_warnings = [], [
                "Skill analysis is missing from the completed graph result."
            ]

        st.divider()
        role = report.request.job_role or "Role not specified"
        location = report.request.location or "Location not specified"
        generated_at = report.generated_at.astimezone(timezone.utc)
        st.header(f"{role} · {location}")
        st.caption(
            "Report generated "
            f"{generated_at.strftime('%d %b %Y, %H:%M UTC')}"
        )

        with st.container(border=True):
            st.subheader("Market summary")
            st.write(report.summary)
            columns = st.columns(3)
            columns[0].metric(
                "Postings analyzed",
                evidence_count,
                help="Unique posting IDs in the report evidence.",
            )
            disclosed = report.compensation.disclosed_postings
            disclosure_rate = (
                disclosed / evidence_count * 100 if evidence_count else None
            )
            columns[1].metric(
                "Salary disclosed",
                f"{disclosed} / {evidence_count}",
                (
                    f"{disclosure_rate:.1f}% of postings"
                    if disclosure_rate is not None
                    else "Rate unavailable"
                ),
                delta_color="off",
                help=(
                    "Disclosed salary values are not necessarily comparable "
                    "when currency or pay period is missing."
                ),
            )
            columns[2].metric(
                "Hiring outlook",
                report.hiring_outlook.label.value,
                f"{report.hiring_outlook.confidence.value} confidence · provisional",
                delta_color="off",
                help=report.hiring_outlook.reasoning,
            )

        st.info(
            f"**Why this outlook:** Based on {evidence_count} collected "
            f"posting(s), {report.hiring_outlook.reasoning}"
        )

        if result.get("warnings"):
            for warning in result["warnings"]:
                st.warning(warning)

        with st.container(border=True):
            st.subheader("Top hiring employers in this sample")
            employer_rows = top_employer_postings(report.evidence)
            if employer_rows:
                st.caption(
                    "Counts are unique postings in this report's evidence, "
                    "not each employer's total vacancies."
                )
                st.dataframe(
                    [
                        {
                            "Employer": row.name,
                            "Postings in evidence": row.count,
                        }
                        for row in employer_rows
                    ],
                    use_container_width=True,
                    hide_index=True,
                )
                for employer in employer_rows:
                    with st.expander(
                        f"{employer.name} · {employer.count} posting(s)"
                    ):
                        st.dataframe(
                            [
                                {
                                    "Posting ID": item.posting_id,
                                    "Title": item.title,
                                    "Location": item.location or "Not listed",
                                    "Source": item.url or "",
                                }
                                for item in report.evidence
                                if item.posting_id in employer.posting_ids
                            ],
                            use_container_width=True,
                            hide_index=True,
                            column_config={
                                "Source": st.column_config.LinkColumn(
                                    "Source", display_text="Open posting"
                                )
                            },
                        )
            else:
                st.info(
                    "Employer names were not available in the report evidence."
                )

        st.subheader("What the postings show")
        st.caption(
            "Each finding is based on the collected sample. Open its evidence "
            "panel to inspect the source postings."
        )
        for insight in report.insights:
            with st.container(border=True):
                title_column, confidence_column = st.columns([4, 1])
                title_column.markdown(
                    f"**{insight.title}** · {insight.dimension}"
                )
                confidence_column.caption(
                    f"{insight.confidence.value} confidence"
                )
                st.write(insight.finding)
                st.caption(
                    f"Evidence: {insight.evidence_count} posting(s)"
                )
                with st.expander(
                    f"View evidence ({len(insight.evidence_posting_ids)} postings)"
                ):
                    source_rows = []
                    for posting_id in insight.evidence_posting_ids:
                        source = evidence_by_id.get(posting_id)
                        if source:
                            source_rows.append(
                                {
                                    "Posting ID": source.posting_id,
                                    "Title": source.title,
                                    "Company": source.company or "Not listed",
                                    "Location": source.location or "Not listed",
                                    "Posted": source.posted_at or "Not listed",
                                    "Source URL": source.url or "",
                                }
                            )
                        else:
                            source_rows.append({"Posting ID": posting_id})
                    if source_rows:
                        st.dataframe(
                            source_rows,
                            use_container_width=True,
                            hide_index=True,
                            column_config={
                                "Source URL": st.column_config.LinkColumn(
                                    "Source", display_text="Open posting"
                                )
                            },
                        )
                    else:
                        st.info("No source posting IDs are available for this insight.")

        st.subheader("Compensation")
        st.caption(
            f"{report.compensation.disclosed_postings} of "
            f"{report.run_notes.postings_analyzed} postings disclosed salary."
        )
        if report.compensation.salary_statistics:
            st.dataframe(
                [
                    {
                        "Currency": item.currency,
                        "Pay period": (
                            "Unavailable"
                            if item.period == "not comparable"
                            else item.period
                        ),
                        "Comparable postings": item.postings_with_comparable_salary,
                        "Minimum": _format_salary(item.minimum),
                        "Maximum": _format_salary(item.maximum),
                        "Median": _format_salary(item.median),
                        "Middle 50% low": _format_salary(
                            item.middle_50_percent_minimum
                        ),
                        "Middle 50% high": _format_salary(
                            item.middle_50_percent_maximum
                        ),
                    }
                    for item in report.compensation.salary_statistics
                ],
                use_container_width=True,
                hide_index=True,
            )
        else:
            if report.compensation.disclosed_postings:
                st.info(
                    f"{report.compensation.disclosed_postings} posting(s) "
                    "disclosed salary, but no comparable statistics are "
                    "available. Missing or unsupported salary details are "
                    "not estimated."
                )
            else:
                st.info(
                    "No salary information was disclosed, so salary statistics "
                    "cannot be calculated."
                )
        if report.compensation.unstandardized_postings:
            st.info(
                f"{report.compensation.unstandardized_postings} salary "
                "disclosure(s) lack a supported currency and/or explicit pay "
                "period. They are excluded from comparisons, not treated as "
                "annual salaries."
            )

        st.subheader("Recommendations")
        st.markdown(
            f"**Suggested title**  \n"
            f"{report.recommendations.suggested_job_title or 'Not enough title evidence'}"
        )
        band = report.recommendations.suggested_salary_band
        if band:
            st.markdown(
                f"**Suggested salary range**  \n"
                f"{band.currency} {band.minimum:,.0f}–"
                f"{band.maximum:,.0f} ({band.period})"
            )
        else:
            st.markdown("**Suggested salary range**  \nNot available")
            if report.compensation.disclosed_postings:
                st.caption(
                    "Salary was disclosed, but a comparable range cannot be "
                    "recommended without standardized pay-period data."
                )
            else:
                st.caption(
                    "A salary range cannot be recommended because no collected "
                    "posting disclosed salary."
                )

        with st.container(border=True):
            st.subheader("Most demanded skills")
            if skill_warnings:
                for warning in skill_warnings:
                    st.warning(warning)
            if skill_rows:
                chart_column, table_column = st.columns([1.5, 1])
                with chart_column:
                    st.bar_chart(
                        {
                            "Skill": [row.name for row in skill_rows],
                            "Postings": [row.count for row in skill_rows],
                        },
                        x="Skill",
                        y="Postings",
                        horizontal=True,
                        x_label="Skill",
                        y_label="Unique postings",
                        height=300,
                    )
                with table_column:
                    st.dataframe(
                        [
                            {
                                "Skill": row.name,
                                "Postings in evidence": row.count,
                            }
                            for row in skill_rows
                        ],
                        use_container_width=True,
                        hide_index=True,
                    )
                    for skill in skill_rows:
                        with st.expander(
                            f"{skill.name} · {skill.count} posting(s)"
                        ):
                            st.dataframe(
                                [
                                    {
                                        "Posting ID": item.posting_id,
                                        "Title": item.title,
                                        "Company": item.company or "Not listed",
                                        "Source": item.url or "",
                                    }
                                    for posting_id in skill.posting_ids
                                    if (item := evidence_by_id.get(posting_id))
                                ],
                                use_container_width=True,
                                hide_index=True,
                                column_config={
                                    "Source": st.column_config.LinkColumn(
                                        "Source", display_text="Open posting"
                                    )
                                },
                            )
            else:
                st.info(
                    "No skills with traceable posting evidence were identified."
                )

        st.subheader("Run notes")
        note_columns = st.columns(2)
        with note_columns[0]:
            with st.expander(
                f"Clarification ({len(report.run_notes.questions_asked)} questions)"
            ):
                if report.run_notes.questions_asked:
                    for question in report.run_notes.questions_asked:
                        st.write(f"- {question}")
                else:
                    st.write("No clarification questions were needed.")
                if report.run_notes.answers_received:
                    st.markdown("**Answers received**")
                    for field, answer in report.run_notes.answers_received.items():
                        st.write(f"- **{field}:** {answer}")
        with note_columns[1]:
            with st.expander(
                f"Assumptions and limitations ({len(report.run_notes.assumptions)})"
            ):
                for assumption in report.run_notes.assumptions:
                    st.write(f"- {assumption}")

        st.subheader("Download report")
        download_json, download_markdown = st.columns(2)
        download_json.download_button(
            "Download JSON",
            data=result["report_json"],
            file_name="market-pulse-report.json",
            mime="application/json",
            use_container_width=True,
        )
        download_markdown.download_button(
            "Download Markdown",
            data=result["report_markdown"],
            file_name="market-pulse-report.md",
            mime="text/markdown",
            use_container_width=True,
        )
