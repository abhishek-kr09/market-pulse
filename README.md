# Market Pulse

**Talent Market Scout** turns a hiring request into an evidence-backed view of live job-market data. Phases 1 and 2 are implemented: the application validates and clarifies hiring requests, searches real Adzuna postings, retries sparse searches, and analyzes demand, disclosed compensation, and skills.

## Completed so far

### Phase 1: Intake and human clarification

- Typed LangGraph `StateGraph` with a Pydantic hiring-request model.
- Validates and normalizes role, location, experience level, work mode, and optional currency.
- Ambiguous or incomplete requests pause with LangGraph `interrupt()`.
- The CLI resumes with `Command(resume=...)` on the same `thread_id`, using a `MemorySaver` checkpointer.
- Clarification is bounded to two rounds and returns a validation error if key details remain missing.

### Phase 2: Live job search and market analysis

- LangChain chat-model integration for Gemini, OpenAI, or Anthropic; default Gemini model is `gemini-3.5-flash-lite`.
- Pydantic structured search plans contain job-title variations, location, Adzuna country code, recency window, and target posting count.
- LLM-bound LangChain `@tool` retrieves real postings from the [Adzuna job search API](https://developer.adzuna.com/docs/search).
- Deduplicates postings by Adzuna/source ID, canonical URL, or title/company/location fallback.
- If fewer than 20 unique postings are found, the graph can broaden the search and retry at most twice. It continues with available evidence and a warning if results remain sparse.
- Analyzes posting counts, titles, categories, and normalized skills. A skill is counted no more than once per posting. Inputs above 200 postings are processed in batches and merged.
- Tracks salary disclosure separately from comparable salary data. Salary periods are annualized only when explicitly available; currencies remain grouped without an exchange-rate source. Missing or unknown-period salaries are not treated as zero or guessed.
- Adzuna rate limits and timeouts use bounded retries. Provider and API errors are surfaced instead of silently substituting data.

## Setup

Use Python 3.11 or newer:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
```

Set `ADZUNA_APP_ID` and `ADZUNA_API_KEY` in `.env`, plus the API key for the selected LLM provider. For Gemini, configure:

```env
LLM_PROVIDER=gemini
LLM_MODEL=gemini-3.5-flash-lite
GEMINI_API_KEY=your_gemini_key
ADZUNA_APP_ID=your_adzuna_app_id
ADZUNA_API_KEY=your_adzuna_api_key
```

Keep `.env` private and never commit API keys.

## Run a market scout

From the project directory:

```powershell
python main.py --request-file .\samples\clear_request.json
```

For an ambiguous request that demonstrates the pause/resume interaction:

```powershell
python main.py --request-file .\samples\ambiguous_request.json
```

The CLI prints the search plan, search history, analysis, and a preview of up to 20 sourced postings.

## Verification

Run the automated suite:

```powershell
python -m pytest -v
```

The current suite has **11 passing tests**, covering intake and resume, search retries, salary handling, skill counts, batching, deduplication, and mocked Adzuna timeout/rate-limit behavior. Those tests mock network and LLM boundaries. Live integration was also verified by running the clear-request sample with configured credentials: the graph returned `analysis_complete`, collected and analyzed 50 real Adzuna postings, and produced demand, compensation-disclosure, and skills findings. In that run, six postings disclosed salary values, but none had a pay period, so comparable salary statistics were correctly left unavailable.

Live postings and resulting market statistics change over time; the example verification is not a permanent market estimate.

## Not implemented yet

Phase 3 remains: final report Pydantic schema, evidence confidence and hiring outlook, polished JSON and Markdown report generation/downloads, and Streamlit dashboard. See [WRITEUP.md](WRITEUP.md) for the architecture summary, failure modes, and future improvements.
