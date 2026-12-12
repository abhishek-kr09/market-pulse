from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from schemas.report import PostingEvidence, SkillRecommendation


@dataclass(frozen=True)
class PostingCount:
    name: str
    count: int
    posting_ids: tuple[str, ...]


def top_employer_postings(
    evidence: Sequence[PostingEvidence],
    limit: int = 5,
) -> list[PostingCount]:
    employer_names: dict[str, str] = {}
    employer_ids: dict[str, set[str]] = {}
    for posting in evidence:
        posting_id = posting.posting_id.strip()
        company = (posting.company or "").strip()
        if not posting_id or not company:
            continue
        key = company.casefold()
        employer_names.setdefault(key, company)
        employer_ids.setdefault(key, set()).add(posting_id)

    return [
        PostingCount(
            name=employer_names[key],
            count=len(posting_ids),
            posting_ids=tuple(sorted(posting_ids)),
        )
        for key, posting_ids in sorted(
            employer_ids.items(),
            key=lambda item: (-len(item[1]), item[0]),
        )[:limit]
    ]


def top_skill_postings(
    analysis: Mapping[str, object],
    evidence: Sequence[PostingEvidence],
    recommendations: Sequence[SkillRecommendation],
    limit: int = 5,
) -> tuple[list[PostingCount], list[str]]:
    evidence_by_id = {
        posting.posting_id: posting
        for posting in evidence
        if posting.posting_id.strip()
    }
    recommendation_counts = {
        item.skill: item.evidence_count for item in recommendations
    }
    raw_skills = analysis.get("skills", [])
    if not isinstance(raw_skills, list):
        return [], ["Skill analysis is not available in the graph result."]

    rows: list[PostingCount] = []
    warnings: list[str] = []
    seen_skills: set[str] = set()
    for raw_skill in raw_skills:
        if not isinstance(raw_skill, dict):
            warnings.append("A skill result had an invalid data shape.")
            continue
        name = raw_skill.get("skill")
        raw_ids = raw_skill.get("evidence_posting_ids")
        if not isinstance(name, str) or not isinstance(raw_ids, list):
            warnings.append("A skill result was missing its name or evidence IDs.")
            continue

        posting_ids = tuple(
            sorted(
                {
                    posting_id
                    for posting_id in raw_ids
                    if isinstance(posting_id, str)
                    and posting_id in evidence_by_id
                }
            )
        )
        count = len(posting_ids)
        analysis_count = raw_skill.get("evidence_count")
        if type(analysis_count) is int and analysis_count != count:
            warnings.append(
                f"Evidence count for {name} differs from the market analysis; "
                f"showing the {count} traceable posting(s)."
            )

        recommendation_count = recommendation_counts.get(name)
        if recommendation_count is not None and recommendation_count != count:
            warnings.append(
                f"Evidence count for {name} differs from the report; "
                f"showing the {count} traceable posting(s)."
            )

        seen_skills.add(name)
        if count:
            rows.append(PostingCount(name, count, posting_ids))

    for name in recommendation_counts.keys() - seen_skills:
        warnings.append(
            f"Evidence IDs for {name} are missing from the market analysis."
        )

    rows.sort(key=lambda item: (-item.count, item.name.casefold()))
    return rows[:limit], list(dict.fromkeys(warnings))
