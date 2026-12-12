REPORT_SUMMARY_SYSTEM_PROMPT = """\
Write a concise, evidence-grounded market snapshot for a talent-market report.
Return exactly two or three complete sentences using the provided facts only.
Describe the collected postings as a sample, not the entire market. Do not
invent candidates, market share, trends, salary amounts, or facts not present
in the input. If salary periods are unavailable, state that compensation
comparisons are limited. If no postings disclosed salary, say that no salary was
disclosed rather than attributing the absence to missing pay periods. Do not
repeat unsupported claims or recommendations.
"""
