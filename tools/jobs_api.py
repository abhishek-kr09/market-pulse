import time
from typing import Any

import httpx
from langchain_core.tools import tool

from config import get_settings
from schemas.search import ADZUNA_COUNTRY_CODES


COUNTRY_CURRENCIES = {
    "at": "EUR",
    "au": "AUD",
    "be": "EUR",
    "br": "BRL",
    "ca": "CAD",
    "ch": "CHF",
    "de": "EUR",
    "es": "EUR",
    "fr": "EUR",
    "gb": "GBP",
    "in": "INR",
    "it": "EUR",
    "mx": "MXN",
    "nl": "EUR",
    "nz": "NZD",
    "pl": "PLN",
    "sg": "SGD",
    "za": "ZAR",
    "us": "USD",
}


class JobsAPIError(RuntimeError):
    pass


def _retry_delay(response: httpx.Response, attempt: int) -> float:
    retry_after = response.headers.get("Retry-After")
    if retry_after:
        try:
            return min(max(float(retry_after), 0.0), 5.0)
        except ValueError:
            pass
    return min(0.5 * (2**attempt), 4.0)


def _request_results(
    *,
    query: str,
    location: str,
    country_code: str,
    results_per_page: int,
    page: int,
    max_days_old: int,
) -> list[dict[str, Any]]:
    settings = get_settings()
    if not settings.adzuna_app_id or not settings.adzuna_api_key:
        raise JobsAPIError(
            "Set ADZUNA_APP_ID and ADZUNA_API_KEY in .env to fetch live job postings."
        )
    if country_code not in ADZUNA_COUNTRY_CODES:
        raise JobsAPIError(f"Unsupported Adzuna country code: {country_code}")
    if not query.strip() or not location.strip():
        raise JobsAPIError("Search query and location must not be empty.")
    if not 1 <= results_per_page <= 50:
        raise JobsAPIError("results_per_page must be between 1 and 50.")
    if not 1 <= page <= 10:
        raise JobsAPIError("page must be between 1 and 10.")
    if not 1 <= max_days_old <= 365:
        raise JobsAPIError("max_days_old must be between 1 and 365.")

    url = (
        f"https://api.adzuna.com/v1/api/jobs/"
        f"{country_code}/search/{page}"
    )
    params = {
        "app_id": settings.adzuna_app_id,
        "app_key": settings.adzuna_api_key,
        "what": query,
        "where": location,
        "results_per_page": results_per_page,
        "max_days_old": max_days_old,
        "content-type": "application/json",
    }

    for attempt in range(settings.adzuna_max_retries + 1):
        try:
            with httpx.Client(
                timeout=settings.adzuna_timeout_seconds,
                follow_redirects=True,
            ) as client:
                response = client.get(url, params=params)
        except httpx.TimeoutException as error:
            if attempt < settings.adzuna_max_retries:
                time.sleep(min(0.5 * (2**attempt), 4.0))
                continue
            raise JobsAPIError(
                "Adzuna request timed out after the configured retries."
            ) from error
        except httpx.TransportError as error:
            if attempt < settings.adzuna_max_retries:
                time.sleep(min(0.5 * (2**attempt), 4.0))
                continue
            raise JobsAPIError(
                "Adzuna could not be reached after the configured retries."
            ) from error

        if response.status_code == 429 or response.status_code >= 500:
            if attempt < settings.adzuna_max_retries:
                time.sleep(_retry_delay(response, attempt))
                continue
            raise JobsAPIError(
                f"Adzuna returned HTTP {response.status_code} after the configured retries."
            )
        try:
            response.raise_for_status()
        except httpx.HTTPStatusError as error:
            raise JobsAPIError(
                f"Adzuna returned HTTP {error.response.status_code}."
            ) from error

        try:
            payload = response.json()
        except ValueError as error:
            raise JobsAPIError("Adzuna returned invalid JSON.") from error
        if not isinstance(payload, dict) or not isinstance(
            payload.get("results"), list
        ):
            raise JobsAPIError("Adzuna response did not contain a results list.")
        if any(not isinstance(job, dict) for job in payload["results"]):
            raise JobsAPIError("Adzuna returned a malformed job posting.")
        return payload["results"]

    raise JobsAPIError("Adzuna search ended without a response.")


def _normalize_job(
    job: dict[str, Any], country_code: str
) -> dict[str, object]:
    company = job.get("company") or {}
    location = job.get("location") or {}
    category = job.get("category") or {}
    if not isinstance(company, dict):
        company = {}
    if not isinstance(location, dict):
        location = {}
    if not isinstance(category, dict):
        category = {}

    return {
        "id": str(job.get("id") or ""),
        "title": str(job.get("title") or "").strip(),
        "company": str(company.get("display_name") or "").strip(),
        "location": str(location.get("display_name") or "").strip(),
        "description": str(job.get("description") or "")[:1600],
        "created": str(job.get("created") or ""),
        "url": str(job.get("redirect_url") or ""),
        "category": str(category.get("label") or ""),
        "contract_type": str(job.get("contract_type") or ""),
        "contract_time": str(job.get("contract_time") or ""),
        "salary_min": job.get("salary_min"),
        "salary_max": job.get("salary_max"),
        "salary_currency": (
            str(job.get("salary_currency") or COUNTRY_CURRENCIES.get(country_code, ""))
            or None
        ),
        "salary_period": job.get("salary_period") or job.get("salary_unit"),
        "salary_is_predicted": bool(job.get("salary_is_predicted", False)),
        "country_code": country_code,
        "source": "Adzuna",
    }


@tool("search_adzuna_jobs")
def search_adzuna_jobs(
    query: str,
    location: str,
    country_code: str,
    results_per_page: int = 50,
    page: int = 1,
    max_days_old: int = 30,
) -> list[dict[str, object]]:
    """Fetch real Adzuna postings for a role query and location."""
    normalized_country = country_code.strip().lower()
    results = _request_results(
        query=query,
        location=location,
        country_code=normalized_country,
        results_per_page=results_per_page,
        page=page,
        max_days_old=max_days_old,
    )
    normalized_jobs = [
        _normalize_job(job, normalized_country) for job in results
    ]
    return normalized_jobs
