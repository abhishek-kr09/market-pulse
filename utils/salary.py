import math
from collections import defaultdict
from collections.abc import Iterable
from statistics import median
from typing import Any


ANNUALIZATION_FACTORS = {
    "annual": 1.0,
    "monthly": 12.0,
    "weekly": 52.0,
    "daily": 260.0,
    "hourly": 2080.0,
}
PERIOD_ALIASES = {
    "annual": "annual",
    "annually": "annual",
    "year": "annual",
    "yearly": "annual",
    "per year": "annual",
    "per annum": "annual",
    "monthly": "monthly",
    "month": "monthly",
    "per month": "monthly",
    "weekly": "weekly",
    "week": "weekly",
    "per week": "weekly",
    "daily": "daily",
    "day": "daily",
    "per day": "daily",
    "hourly": "hourly",
    "hour": "hourly",
    "per hour": "hourly",
}


def _number(value: object) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    result = float(value)
    if not math.isfinite(result) or result <= 0:
        return None
    return result


def salary_is_disclosed(posting: dict[str, Any]) -> bool:
    return _number(posting.get("salary_min")) is not None or _number(
        posting.get("salary_max")
    ) is not None


def extract_annual_salary_observation(
    posting: dict[str, Any],
) -> dict[str, object] | None:
    low = _number(posting.get("salary_min"))
    high = _number(posting.get("salary_max"))
    if low is None and high is None:
        return None

    currency = str(posting.get("salary_currency") or "").strip().upper()
    period_value = posting.get("salary_period")
    period = (
        PERIOD_ALIASES.get(str(period_value).strip().lower())
        if period_value is not None
        else None
    )
    if (
        len(currency) != 3
        or not currency.isalpha()
        or period not in ANNUALIZATION_FACTORS
    ):
        return None
    if low is not None and high is not None and low > high:
        return None

    factor = ANNUALIZATION_FACTORS[period]
    return {
        "posting_id": str(posting.get("id") or ""),
        "currency": currency,
        "annual_min": low * factor if low is not None else None,
        "annual_max": high * factor if high is not None else None,
    }


def _percentile(values: list[float], percentile: float) -> float:
    ordered = sorted(values)
    position = (len(ordered) - 1) * percentile
    lower_index = math.floor(position)
    upper_index = math.ceil(position)
    if lower_index == upper_index:
        return ordered[lower_index]
    fraction = position - lower_index
    return ordered[lower_index] + (
        ordered[upper_index] - ordered[lower_index]
    ) * fraction


def summarize_salary_observations(
    observations: Iterable[dict[str, object]],
    disclosed_count: int,
    requested_currency: str | None = None,
) -> dict[str, object]:
    grouped: dict[str, list[dict[str, object]]] = defaultdict(list)
    for observation in observations:
        grouped[str(observation["currency"])].append(observation)

    groups: list[dict[str, object]] = []
    for currency, records in sorted(grouped.items()):
        midpoints: list[float] = []
        bounds: list[float] = []
        for record in records:
            low = record["annual_min"]
            high = record["annual_max"]
            if isinstance(low, (int, float)):
                bounds.append(float(low))
            if isinstance(high, (int, float)):
                bounds.append(float(high))
            if isinstance(low, (int, float)) and isinstance(high, (int, float)):
                midpoints.append((float(low) + float(high)) / 2)
            elif isinstance(low, (int, float)):
                midpoints.append(float(low))
            elif isinstance(high, (int, float)):
                midpoints.append(float(high))

        groups.append(
            {
                "currency": currency,
                "period": "annualized",
                "postings_with_comparable_salary": len(records),
                "minimum": min(bounds) if bounds else None,
                "maximum": max(bounds) if bounds else None,
                "median": median(midpoints) if midpoints else None,
                "middle_50_percent": {
                    "minimum": _percentile(midpoints, 0.25) if midpoints else None,
                    "maximum": _percentile(midpoints, 0.75) if midpoints else None,
                },
                "median_basis": (
                    "Per-posting midpoint of the reported range; a single reported "
                    "bound is used when the other bound is absent."
                ),
                "evidence_posting_ids": [
                    record["posting_id"] for record in records
                ],
            }
        )

    assumptions = [
        "Hourly salaries are annualized at 2,080 hours per year; daily salaries at "
        "260 workdays; weekly salaries at 52 weeks; monthly salaries at 12 months."
    ]
    requested = requested_currency.upper() if requested_currency else None
    if requested and any(group["currency"] != requested for group in groups):
        assumptions.append(
            "Currency conversion is not applied; salary statistics remain grouped "
            "by the posting currency."
        )

    return {
        "disclosed_postings": disclosed_count,
        "comparable_postings": sum(
            int(group["postings_with_comparable_salary"]) for group in groups
        ),
        "unstandardized_postings": max(
            disclosed_count
            - sum(int(group["postings_with_comparable_salary"]) for group in groups),
            0,
        ),
        "requested_currency": requested,
        "groups": groups,
        "assumptions": assumptions,
    }
