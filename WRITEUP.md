# Market Pulse: Talent Market Scout

## Status

Phases 1 and 2 are implemented and verified. Phase 1 provides typed request intake and a real LangGraph human-in-the-loop pause/resume. Phase 2 extends the graph to plan searches, retrieve real Adzuna job postings, retry sparse searches, and analyze demand, compensation disclosure, and skills. The automated test suite passed all 11 tests, and a live clear-request run completed with 50 Adzuna postings analyzed.

## Architecture and graph flow

The application uses a typed LangGraph `StateGraph` with a compact state for the request, clarification, search plan/history, fetched postings, analysis, warnings, and errors. Pydantic validates hiring requests and LLM-generated search plans. Intake normalizes input and routes incomplete or generic requests to clarification.

Clarification is a genuine graph pause: the clarification node calls LangGraph `interrupt()`, the graph saves state with `MemorySaver`, and the CLI resumes with `Command(resume=answers)` and the original `thread_id`. The interaction asks up to three questions per round and stops with an explicit error if the request remains incomplete after two rounds.

For a valid request, a configured LangChain chat model creates a structured search plan containing title variations, location, Adzuna country code, recency window, and target posting count. The fetch node binds the `search_adzuna_jobs` LangChain `@tool` to the model, allowing it to select relevant searches. The tool calls Adzuna's live job-search endpoint with credentials loaded from `.env`. Results are deduplicated before checking the posting threshold. If fewer than 20 unique postings are available, the graph can ask the model for broader role-related searches and retry at most twice.

## Analysis and evidence

Demand metrics summarize the titles and categories in the collected postings. Skills are extracted from posting titles, descriptions, and categories; common spelling variants are normalized and each skill counts at most once per posting. Evidence IDs are retained for skill findings. Analysis processes postings in batches of 200 and merges batch results.

Compensation handling distinguishes salary disclosure from comparable salary data. Missing salary is never set to zero. A salary is annualized only if its currency and pay period are explicit and supported; separate currencies are not converted without a trusted exchange-rate source. Adzuna responses may disclose a salary range without a pay period, so such values are recorded as disclosed but excluded from comparable statistics rather than assigning an assumed period.

The live verification run analyzed 50 postings for Data Analyst roles around Bengaluru. Six postings disclosed salary values, but no salary period was provided, so the run correctly reported no comparable salary statistics. This illustrates an evidence limitation, not missing or fabricated data. Job postings and their counts are time-sensitive.

## Robustness and tests

Adzuna timeouts and rate limits receive bounded retries. Other API failures, missing provider credentials, unsupported provider configuration, invalid structured plans, and LLM tool-selection failures are surfaced explicitly. The application does not replace failed searches with synthetic postings.

All 11 automated tests passed. They cover request validation and clarification resume, bounded search broadening, mocked API timeout/rate-limit handling, deduplication, per-posting skill counts, salary-period handling, and analysis batching. The live smoke test additionally confirmed that a configured LLM and Adzuna account can fetch and analyze real postings.

## Remaining work

Phase 3 will add the final Pydantic report schema, evidence confidence levels, recommendations and hiring outlook, polished JSON and Markdown outputs, and Streamlit presentation/downloads. Later improvements could include verified salary-period enrichment, a trusted foreign-exchange source, broader source-quality scoring, additional job boards, and deployment monitoring.
