# Market Pulse: Talent Market Scout

## Status and purpose

Phases 1–3 are implemented. Market Pulse turns a hiring request into a traceable market snapshot using live Adzuna postings. The graph handles intake and human clarification, search planning and retries, evidence-based analysis, and report generation. A Streamlit app presents the report and allows JSON and Markdown downloads. Phase 4 focuses on clean-setup verification and submission readiness.

## Graph architecture and human review

The workflow is a typed LangGraph `StateGraph`. Pydantic models validate hiring requests, structured search plans, report summaries, and the final report. Intake normalizes role, location, experience level, work mode, and optional currency. Ambiguous requests route to a clarification node that calls `interrupt()`. The CLI or Streamlit dashboard resumes with `Command(resume=answers)` and the original `thread_id`; `MemorySaver` preserves the paused state. The graph limits clarification to two rounds and retains questions and answers for report run notes.

For clear requests, the graph asks the configured LangChain chat model for a structured search plan, including job-title variations, location, Adzuna country code, recency window, and target count. The fetch node binds the `search_adzuna_jobs` LangChain `@tool` to the LLM, which chooses searches. The tool calls Adzuna's live job-search endpoint using credentials from `.env`. Postings are deduplicated and checked for volume. If fewer than 20 unique postings are found, the graph can ask for broader relevant queries and retry no more than twice.

## Analysis, reporting, and evidence

Demand metrics summarize the titles and categories in the collected postings. Skills are normalized across common variants, counted at most once per posting, and associated with evidence posting IDs. Datasets above 200 postings are processed in batches and merged.

Compensation analysis separates disclosure from comparable salary data. It does not treat missing salaries as zero. Only supported currencies and explicit pay periods are normalized and compared; currencies are not converted without an exchange-rate source. When source postings provide salary amounts without a period, the amounts are retained as disclosures but excluded from salary statistics.

The Pydantic report includes a two- or three-sentence market summary, evidence-backed insights with counts/confidence/source IDs, recommendations, compensation statistics where supported, exactly one hiring-outlook category, and run notes. JSON and readable Markdown are generated from the validated report. Each statistic is tied to collected posting evidence. The outlook is explicitly provisional and low-confidence Competitive because the job-posting dataset does not measure candidate supply or time-to-fill.

The Streamlit dashboard collects the request, presents clarification questions when the graph pauses, displays the report, and offers JSON and Markdown downloads. Employer and skill counts are derived from report evidence; the demanded-skills chart uses those same unique posting counts. The CLI provides the same graph flow and prints both report formats.

## Failure handling and verification

Missing credentials, invalid LLM output, provider errors, unsupported tool calls, Adzuna timeouts, rate limits, and other API failures are surfaced explicitly. Network/API retries are bounded, as are broadening and clarification loops. Sparse results continue with a warning instead of invented jobs or statistics.

Automated tests cover clear intake, clarification pause/resume, search retries, deduplication, compensation and skill analysis, report schema/output/error handling, evidence-based dashboard counts, and Streamlit clear/ambiguous interactions. API boundaries are mocked in tests; the two sample scenarios can be run with live credentials for current market data. A previously verified live Adzuna run for Data Analyst roles around Bengaluru collected and analyzed 50 postings. Six disclosed salary values had no explicit pay period, so comparable salary statistics were omitted.

## Phase 4 status

The clear and ambiguous sample Markdown files document expected workflow behavior without embedding invented market figures. A fresh virtual-environment run, live report generation, and short demo remain to be verified before submission. Longer-term improvements could include verified salary-period enrichment, a trusted foreign-exchange source, richer source-quality scoring, additional job boards, persistent history, and deployment monitoring.
