# Ambiguous request scenario

This scenario uses [`ambiguous_request.json`](ambiguous_request.json), which
intentionally omits experience level and work mode.

```powershell
python main.py --request-file .\samples\ambiguous_request.json
```

Expected workflow:

- The clarification node pauses the graph and asks the missing questions.
- The CLI collects answers and resumes with `Command(resume=...)` on the same
  `thread_id`.
- The graph continues with live Adzuna searches and produces JSON and Markdown
  market reports.

When testing through Streamlit, the clarification questions appear in the
dashboard and the response continues the same graph thread. No static job
market figures are included because the eventual report depends on live data.
