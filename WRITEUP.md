# Technical Overview

## Objective

Market Pulse is a talent-market scouting application that turns a hiring
request into a concise, traceable report. Its scope is intentionally focused:
collect current Adzuna postings, summarize observable demand and skills, report
only defensible compensation statistics, and make the evidence inspectable.

## Design

The backend is a typed LangGraph `StateGraph`. Intake validates the request
through Pydantic. If required information is unclear, the clarification node
uses `interrupt()` to pause execution. The CLI or Streamlit dashboard collects
answers and resumes with `Command(resume=...)`, the same `thread_id`, and a
`MemorySaver` checkpoint; the graph is not restarted.

For a clear request, the LLM creates a structured search plan. The fetch node
binds the Adzuna search `@tool` to the model, which selects relevant title
queries. Results are normalized and deduplicated before checking volume. When
fewer than 20 unique postings are available, the graph broadens the search at
most twice and continues with available evidence.

Analysis covers posting volume, categories, compensation, and normalized
skills. A skill contributes at most once per posting. Datasets larger than 200
postings are analyzed in batches and merged. The report is validated with
Pydantic and rendered as JSON and Markdown.

## Evidence and safeguards

Insights retain posting IDs and source links so users can inspect their basis.
Dashboard employer and skill counts are computed from unique report evidence,
and the skills chart uses the same evidence-backed counts.

Salary disclosure is not treated as comparable compensation. Salary statistics
are shown only when the currency and pay period can be supported; unknown
periods are not annualized, missing values are not treated as zero, and
currencies are not silently converted. The hiring outlook is explicitly
provisional because job postings alone do not measure candidate supply or
time-to-fill.

## Operations and verification

Configuration is loaded from a local `.env` file. The application supports
Gemini, OpenAI, or Anthropic for language-model calls and Adzuna for job data.
Missing credentials, provider failures, invalid outputs, API timeouts, and
rate limits are surfaced; network retries and search broadening are bounded.

The Streamlit dashboard and CLI share the same graph. Automated tests cover
clear intake, interrupt/resume, retries, deduplication, salary and skill
analysis, report validation, API failures, and dashboard interactions. The
latest clean-environment run completed with **18 passing tests**.

## Limitations

The report describes a changing, retrieved sample rather than the entire labor
market. Salary availability depends on source disclosure and explicit periods.
The outlook remains a cautious signal, not a forecast of time-to-hire or
candidate availability.
