import httpx
import pytest

import tools.jobs_api as jobs_api
from config import Settings
from tools.jobs_api import JobsAPIError, search_adzuna_jobs


def _settings(retries: int = 2) -> Settings:
    return Settings(
        llm_provider="gemini",
        llm_model="test-model",
        gemini_api_key=None,
        openai_api_key=None,
        anthropic_api_key=None,
        adzuna_app_id="test-id",
        adzuna_api_key="test-key",
        adzuna_timeout_seconds=1,
        adzuna_max_retries=retries,
    )


def _patch_client(monkeypatch, handler) -> None:
    real_client = httpx.Client
    transport = httpx.MockTransport(handler)
    monkeypatch.setattr(
        jobs_api.httpx,
        "Client",
        lambda **kwargs: real_client(transport=transport, **kwargs),
    )
    monkeypatch.setattr(jobs_api, "get_settings", _settings)
    monkeypatch.setattr(jobs_api.time, "sleep", lambda _duration: None)


def test_adzuna_retries_rate_limit_and_normalizes_posting(monkeypatch) -> None:
    calls = 0

    def handler(request):
        nonlocal calls
        calls += 1
        if calls == 1:
            return httpx.Response(429, headers={"Retry-After": "0"})
        return httpx.Response(
            200,
            json={
                "results": [
                    {
                        "id": 123,
                        "title": "Data Analyst",
                        "company": {"display_name": "Example"},
                        "location": {"display_name": "Bengaluru"},
                        "salary_min": 60000,
                        "salary_max": 80000,
                        "description": "SQL and Python",
                        "redirect_url": "https://example.test/jobs/123",
                    }
                ]
            },
        )

    _patch_client(monkeypatch, handler)
    result = search_adzuna_jobs.func(
        query="Data Analyst",
        location="Bengaluru",
        country_code="in",
    )

    assert calls == 2
    assert result[0]["id"] == "123"
    assert result[0]["salary_currency"] == "INR"
    assert result[0]["salary_period"] is None


def test_adzuna_timeout_is_reported_after_retries(monkeypatch) -> None:
    calls = 0

    def handler(_request):
        nonlocal calls
        calls += 1
        raise httpx.ReadTimeout("timed out")

    _patch_client(monkeypatch, handler)
    monkeypatch.setattr(jobs_api, "get_settings", lambda: _settings(retries=1))

    with pytest.raises(JobsAPIError, match="timed out"):
        search_adzuna_jobs.func(
            query="Engineer",
            location="Austin",
            country_code="us",
        )
    assert calls == 2
