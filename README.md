# Market Pulse

**Talent Market Scout** turns a hiring request into an evidence-backed view of live job-market data. Phases 1–3 are implemented: request intake and clarification, live Adzuna search and analysis, and Pydantic JSON/Markdown report generation in a Streamlit dashboard.

## Features

- Typed LangGraph `StateGraph` with Pydantic request validation.
- Human-in-the-loop clarification pauses with LangGraph `interrupt()` and resumes via `Command(resume=...)` on the same `thread_id`, checkpointed with `MemorySaver`.
- Structured LLM search plans and LLM-selected calls to a LangChain `@tool` for the live Adzuna Jobs API.
- Duplicate removal, sparse-result broadening (up to two retries), and bounded Adzuna timeout/rate-limit retries.
- Demand, compensation disclosure, and normalized skill analysis. Skills are counted once per posting; datasets over 200 postings are batched.
- Pydantic-validated report with evidence counts and posting IDs, confidence levels, recommendations, a hiring outlook, assumptions/run notes, and source references.
- Streamlit dashboard with employer counts and skill counts derived from traceable report evidence, a demanded-skills bar chart, and JSON/Markdown downloads.
- Salary statistics use only disclosed values with supported currency and explicit pay period. Values without period are not annualized by assumption; currencies are not silently converted.

## Setup

Use Python 3.11 or newer:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
```

Configure `.env` with Adzuna credentials and one LLM provider. For Gemini:

```env
LLM_PROVIDER=gemini
LLM_MODEL=gemini-3.5-flash-lite
GEMINI_API_KEY=your_gemini_key
ADZUNA_APP_ID=your_adzuna_app_id
ADZUNA_API_KEY=your_adzuna_api_key
```

Other supported providers are `openai` and `anthropic`, using `OPENAI_API_KEY` or `ANTHROPIC_API_KEY`. Keep `.env` private; never commit API keys.

## Run Instructions

### Streamlit dashboard

```powershell
streamlit run app.py
```

Enter the role, location, experience level, work mode, and optional currency. Ambiguous requests pause in the dashboard for clarification and continue on the same graph thread. After analysis, the app displays the report and provides **Download JSON** and **Download Markdown** buttons.
While a report is being generated, a progress indicator appears. The dashboard also shows the employers and skills most represented in the collected sample, salary availability, hiring outlook, confidence, and evidence counts. Evidence posting IDs are tucked into expandable source tables so the main insights stay readable.

### Command line

Run a clear request:

```powershell
python main.py --request-file .\samples\clear_request.json
```

Run an ambiguous request (the CLI prompts for clarification before resuming):

```powershell
python main.py --request-file .\samples\ambiguous_request.json
```

The CLI asks clarification questions when needed, then prints the structured JSON report and Markdown report.

## Report and evidence notes

- Summary: two or three sentences describing the collected sample, not the entire market.
- Insights: findings include evidence count, confidence, and posting IDs.
- Recommendations: most common collected title, top observed skills, and a salary band only when comparable data supports one.
- Compensation: reports disclosure percentage and currency-specific minimum, maximum, median, and middle 50% range when the source includes usable salary periods. Otherwise it explains why those statistics are unavailable.
- Hiring outlook: one of Favourable, Competitive, or Hard to fill. Because the current posting dataset does not measure candidate supply or time-to-fill, the current report uses a low-confidence provisional Competitive outlook and states that limitation.
- Run notes: clarification questions/answers, analyzed posting count, and assumptions.
- Evidence: collected posting IDs and source links allow findings to be traced back to the retrieved records.

Adzuna's standard search response may omit salary pay periods. In the verified Bengaluru example, the run analyzed 50 postings; six disclosed salary values, but none contained pay-period information, so comparable salary statistics were correctly left unavailable. Results vary as job listings change.

## Tests

```powershell
python -m pytest -v
```

Automated tests mock LLM and API boundaries; they cover graph routing and resume, bounded retries, timeouts/rate limits, salary normalization limits, skill counts, batching, report validation, and provider errors. For live integration, configure valid credentials and run either sample command or the dashboard.

## Phase 4 status

Phases 1–3 are implemented. The clear and ambiguous sample scenarios are documented in `samples/`; run them with configured API credentials to generate fresh reports. The test suite also includes Streamlit interaction coverage and checks for missing salaries, sparse results, and API failures. Complete a clean-environment run and record a demo before submission. See [WRITEUP.md](WRITEUP.md) for the technical overview.
