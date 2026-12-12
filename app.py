from uuid import uuid4

import streamlit as st
from langchain_core.exceptions import LangChainException
from langgraph.types import Command

from graph import graph
from schemas.report import MarketReport


st.set_page_config(page_title="Market Pulse", page_icon="📊", layout="wide")
st.markdown(
    """
    <style>
    .block-container { max-width: 1180px; padding-top: 2rem; padding-bottom: 4rem; }
    .mp-eyebrow { color: #22c9b8; font-size: .82rem; font-weight: 700;
                  letter-spacing: .12em; text-transform: uppercase; }
    .mp-subtitle { opacity: .76; margin-top: -.5rem; margin-bottom: 1.5rem; }
    .mp-loader { display: flex; align-items: center; gap: .9rem;
                 padding: 1rem 1.1rem; margin: .8rem 0 1.2rem;
                 border: 1px solid rgba(34, 201, 184, .35);
                 border-radius: 14px;
                 background: linear-gradient(100deg,
                   rgba(34, 201, 184, .12), rgba(34, 201, 184, .03)); }
    .mp-orbit { width: 30px; height: 30px; flex: 0 0 30px;
                border: 3px solid rgba(34, 201, 184, .22);
                border-top-color: #22c9b8; border-radius: 50%;
                animation: mp-spin .85s linear infinite; }
    .mp-loader-title { font-weight: 700; }
    .mp-loader-copy { opacity: .72; font-size: .88rem; }
    .mp-confidence { color: #22c9b8; font-weight: 700; }
    .mp-source-link { overflow-wrap: anywhere; }
    @keyframes mp-spin { to { transform: rotate(360deg); } }
    @media (prefers-reduced-motion: reduce) {
      .mp-orbit { animation: none; }
    }
    </style>
    """,
    unsafe_allow_html=True,
)

st.markdown('<div class="mp-eyebrow">Talent Market Scout</div>', unsafe_allow_html=True)
st.title("Market Pulse")
st.markdown(
    '<div class="mp-subtitle">Turn a hiring request into a clear, '
    "evidence-backed market snapshot.</div>",
    unsafe_allow_html=True,
)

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


def _run_with_animation(
    input_value: dict[str, object] | Command,
    config: dict[str, dict[str, str]],
) -> dict[str, object]:
    loader = st.empty()
    loader.markdown(
        """
        <div class="mp-loader">
          <div class="mp-orbit"></div>
          <div>
            <div class="mp-loader-title">Scouting the talent market</div>
            <div class="mp-loader-copy">
              Planning searches · collecting live postings · analyzing evidence
            </div>
          </div>
        </div>
        """,
        unsafe_allow_html=True,
    )
    try:
        return graph.invoke(input_value, config=config)
    finally:
        loader.empty()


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
            _run_with_animation(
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
                _run_with_animation(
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
        st.divider()
        st.header("Your market snapshot")
        st.markdown("#### Summary")
        st.write(report.summary)

        columns = st.columns(3)
        columns[0].metric(
            "Postings analyzed",
            report.run_notes.postings_analyzed,
            help="Unique postings retained after deduplication.",
        )
        percentage = report.compensation.disclosure_percentage
        columns[1].metric(
            "Salary disclosed",
            (
                f"{report.compensation.disclosed_postings} / "
                f"{report.run_notes.postings_analyzed}"
            ),
            (
                f"{percentage:.1f}% of postings"
                if percentage is not None
                else "Rate unavailable"
            ),
            delta_color="off",
            help="A disclosed salary is not necessarily comparable if its pay period is missing.",
        )
        columns[2].metric(
            "Hiring outlook",
            report.hiring_outlook.label.value,
            f"{report.hiring_outlook.confidence.value} confidence · provisional",
            delta_color="off",
            help=report.hiring_outlook.reasoning,
        )

        if result.get("warnings"):
            for warning in result["warnings"]:
                st.warning(warning)

        st.subheader("What the postings show")
        st.caption(
            "Each finding is based on the collected sample. Open its evidence "
            "panel to inspect the source postings."
        )
        evidence_by_id = {
            item.posting_id: item for item in report.evidence
        }
        for insight in report.insights:
            with st.container(border=True):
                title_column, confidence_column = st.columns([4, 1])
                title_column.markdown(
                    f"**{insight.title}**  \n"
                    f"<span class='mp-eyebrow'>{insight.dimension}</span>",
                    unsafe_allow_html=True,
                )
                confidence_column.markdown(
                    f"<span class='mp-confidence'>"
                    f"{insight.confidence.value} confidence</span>",
                    unsafe_allow_html=True,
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
                        "Pay period": item.period,
                        "Comparable postings": item.postings_with_comparable_salary,
                        "Minimum": item.minimum,
                        "Maximum": item.maximum,
                        "Median": item.median,
                        "Middle 50% low": item.middle_50_percent_minimum,
                        "Middle 50% high": item.middle_50_percent_maximum,
                    }
                    for item in report.compensation.salary_statistics
                ],
                use_container_width=True,
                hide_index=True,
            )
        else:
            st.info(
                "No postings disclosed salary, so salary statistics "
                "cannot be calculated."
            )
        if (
            report.compensation.unstandardized_postings
            or report.recommendations.salary_band_limitation
        ):
            st.caption(
                report.recommendations.salary_band_limitation
                or (
                    f"{report.compensation.unstandardized_postings} salary "
                    "disclosure(s) could not be standardized."
                )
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
        if report.recommendations.salary_band_limitation:
            st.caption(report.recommendations.salary_band_limitation)
        st.markdown("**Skills to consider**")
        if report.recommendations.top_skills:
            for skill in report.recommendations.top_skills:
                st.write(
                    f"- {skill.skill} — mentioned in "
                    f"{skill.evidence_count} posting(s)"
                )
        else:
            st.write("No skills could be identified in the collected text.")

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
