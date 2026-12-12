# Market Pulse

### Talent Market Scout

Market Pulse turns a hiring request into an evidence-backed snapshot of the
talent market. It searches live Adzuna job postings, summarizes demand, skills,
and supported salary data, then produces downloadable JSON and Markdown
reports.

## What it does

- **Clarifies ambiguous requests:** LangGraph pauses for human input and resumes
  the same checkpointed thread.
- **Searches live postings:** an LLM plans relevant title variations and selects
  searches through the Adzuna LangChain tool.
- **Retries responsibly:** deduplicates results and broadens sparse searches at
  most twice.
- **Keeps findings traceable:** insight counts, employer and skill counts, and
  expandable evidence refer to collected postings.
- **Avoids invented compensation:** salary comparisons require usable currency
  and explicit pay-period information.
- **Generates practical reports:** a Streamlit dashboard provides a skills
  chart, hiring outlook, recommendations, and JSON/Markdown downloads.

## Workflow

1. Validate the role, location, experience level, work mode, and optional
   currency.
2. Ask clarification questions when required; resume using the same
   `thread_id`.
3. Plan searches, retrieve and deduplicate Adzuna postings, then retry a sparse
   search up to two times.
4. Analyze demand, compensation disclosures, and normalized skills. Inputs over
   200 postings are processed in batches.
5. Validate and display the report, including confidence, evidence counts,
   assumptions, and source references.

## Architecture

| Component | Responsibility |
| --- | --- |
| LangGraph `StateGraph` | Typed workflow state, routing, retries, and checkpoints |
| LangChain model and `@tool` | Search planning and Adzuna tool selection |
| Adzuna Jobs API | Live job-posting source |
| Pydantic | Request, plan, and report validation |
| Streamlit | Hiring form, clarification, dashboard, and downloads |

`MemorySaver` stores graph checkpoints. The CLI and Streamlit UI use
`Command(resume=...)` with the original thread ID to continue interrupted
requests.

## Requirements

- Python 3.11+
- Adzuna API credentials
- One supported LLM provider: Gemini, OpenAI, or Anthropic

## Setup

Run these commands from the project directory in PowerShell:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
```

Set the provider and credentials in `.env`. For Gemini:

```env
LLM_PROVIDER=gemini
LLM_MODEL=gemini-3.5-flash-lite
GEMINI_API_KEY=your_gemini_key
ADZUNA_APP_ID=your_adzuna_app_id
ADZUNA_API_KEY=your_adzuna_api_key
```

For OpenAI or Anthropic, set `LLM_PROVIDER` to `openai` or `anthropic` and
provide `OPENAI_API_KEY` or `ANTHROPIC_API_KEY`. Keep `.env` local; never commit
API credentials.

## Run

### Streamlit dashboard

```powershell
streamlit run app.py
```

Enter the hiring request and select **Generate market report**. If the request
needs clarification, answer the displayed questions and choose **Continue to
market search**. The report page includes source evidence and separate JSON
and Markdown download buttons.

### Command line

Run a complete request:

```powershell
python main.py --request-file .\samples\clear_request.json
```

Run an intentionally ambiguous request. The CLI will prompt for missing
information and resume the same graph thread:

```powershell
python main.py --request-file .\samples\ambiguous_request.json
```

The files under `samples/` document these scenarios. Live results vary with
current listings and configured API access.

## Reading the report

- Posting counts describe the collected sample, not the entire labor market.
- Skills are normalized and counted once per unique posting.
- Salary disclosure is separate from comparable salary data. Missing or
  unsupported pay periods are not treated as annual salaries or zero.
- Hiring outlook is provisional: the posting sample does not measure candidate
  supply or time-to-fill.
- Confidence, evidence counts, source posting IDs, and assumptions accompany
  the findings.

## Tests

```powershell
python -m pytest -v
```

The suite covers graph routing and resume, search broadening, deduplication,
API error handling, salary and skill analysis, report validation, dashboard
counts, and Streamlit clear/ambiguous interactions. The latest clean-environment
run completed with **18 passed**.

## Project files

```text
app.py                  Streamlit dashboard
main.py                 CLI
graph.py                LangGraph workflow
nodes/                  Workflow nodes
schemas/                Pydantic schemas
tools/jobs_api.py       Adzuna integration
utils/                  Analysis and dashboard helpers
samples/                Clear and ambiguous request scenarios
tests/                  Unit and Streamlit interaction tests
WRITEUP.md              Technical overview
```
