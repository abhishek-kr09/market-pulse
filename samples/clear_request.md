# Clear request scenario

This scenario uses [`clear_request.json`](clear_request.json) to exercise a
fully specified hiring request.

```powershell
python main.py --request-file .\samples\clear_request.json
```

Expected workflow:

- The intake node validates the request without raising a clarification
  interrupt.
- The graph plans and runs live Adzuna searches, deduplicates results, and
  analyzes the available postings.
- The CLI prints the generated JSON and Markdown market reports.

The report is generated from current job listings and configured API
credentials. No static market figures are included here because listing counts,
salary disclosures, and skills change over time.
