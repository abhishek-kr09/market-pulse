from collections import Counter, defaultdict
from typing import Any

from state import ScoutState
from utils.salary import (
    extract_annual_salary_observation,
    salary_is_disclosed,
    summarize_salary_observations,
)
from utils.skills import extract_skills


ANALYSIS_BATCH_SIZE = 200
MAX_SKILLS_IN_SUMMARY = 20


def _analyze_batch(
    postings: list[dict[str, Any]],
) -> dict[str, Any]:
    title_counts: Counter[str] = Counter()
    category_counts: Counter[str] = Counter()
    skill_evidence: dict[str, set[str]] = defaultdict(set)
    salary_disclosed_count = 0
    salary_observations: list[dict[str, object]] = []

    for index, posting in enumerate(postings):
        title = str(posting.get("title") or "").strip()
        category = str(posting.get("category") or "").strip()
        if title:
            title_counts[title] += 1
        if category:
            category_counts[category] += 1

        evidence_id = str(
            posting.get("evidence_id") or posting.get("id") or ""
        )
        if not evidence_id:
            evidence_id = "|".join(
                str(posting.get(field) or "")
                for field in ("title", "company", "location")
            )
        if not evidence_id.strip("|"):
            evidence_id = f"unidentified-{index}"
        for skill in extract_skills(posting):
            skill_evidence[skill].add(evidence_id)

        if salary_is_disclosed(posting):
            salary_disclosed_count += 1
            observation = extract_annual_salary_observation(posting)
            if observation is not None:
                salary_observations.append(observation)

    return {
        "postings_processed": len(postings),
        "title_counts": title_counts,
        "category_counts": category_counts,
        "skill_evidence": skill_evidence,
        "salary_disclosed_count": salary_disclosed_count,
        "salary_observations": salary_observations,
    }


def analyze_postings(
    postings: list[dict[str, Any]],
    requested_currency: str | None = None,
) -> dict[str, object]:
    batch_results = [
        _analyze_batch(postings[start : start + ANALYSIS_BATCH_SIZE])
        for start in range(0, len(postings), ANALYSIS_BATCH_SIZE)
    ]

    title_counts: Counter[str] = Counter()
    category_counts: Counter[str] = Counter()
    skill_posting_ids: dict[str, set[str]] = defaultdict(set)
    salary_observations: list[dict[str, object]] = []
    salary_disclosed_count = 0
    for result in batch_results:
        title_counts.update(result["title_counts"])
        category_counts.update(result["category_counts"])
        for skill, evidence_ids in result["skill_evidence"].items():
            skill_posting_ids[skill].update(evidence_ids)
        salary_disclosed_count += result["salary_disclosed_count"]
        salary_observations.extend(result["salary_observations"])

    skills = [
        {
            "skill": skill,
            "evidence_count": len(evidence_ids),
            "evidence_posting_ids": sorted(evidence_ids),
        }
        for skill, evidence_ids in sorted(
            skill_posting_ids.items(), key=lambda item: (-len(item[1]), item[0])
        )[:MAX_SKILLS_IN_SUMMARY]
    ]
    salary_analysis = summarize_salary_observations(
        salary_observations,
        disclosed_count=salary_disclosed_count,
        requested_currency=requested_currency,
    )
    posting_count = len(postings)
    return {
        "postings_analyzed": posting_count,
        "batch_size": ANALYSIS_BATCH_SIZE,
        "batch_count": len(batch_results),
        "demand": {
            "posting_volume": posting_count,
            "top_titles": [
                {"title": title, "evidence_count": count}
                for title, count in title_counts.most_common(10)
            ],
            "categories": [
                {"category": category, "evidence_count": count}
                for category, count in category_counts.most_common(10)
            ],
        },
        "compensation": {
            **salary_analysis,
            "disclosure_percentage": (
                round(salary_disclosed_count * 100 / posting_count, 1)
                if posting_count
                else None
            ),
        },
        "skills": skills,
        "analysis_notes": [
            "Skill counts are unique postings mentioning each normalized skill "
            "in title, description, or category.",
            "Only explicit salary periods are annualized. Unknown-period salary "
            "figures are counted as disclosed but excluded from comparable salary "
            "statistics.",
            "Each count is computed from the deduplicated Adzuna postings retained "
            "in graph state.",
        ],
    }


def analyze_market_node(state: ScoutState) -> dict[str, object]:
    postings = state.get("jobs", [])
    request = state.get("validated_request", {})
    analysis = analyze_postings(postings, request.get("currency"))
    warnings = list(state.get("warnings", []))
    retry_count = state.get("retry_count", 0)
    if len(postings) < 20:
        warnings.append(
            f"Only {len(postings)} unique posting(s) were available after "
            f"{retry_count} broadened search attempt(s); interpret findings "
            "cautiously."
        )
    return {
        "market_analysis": analysis,
        "warnings": warnings,
        "status": "analysis_complete",
    }
