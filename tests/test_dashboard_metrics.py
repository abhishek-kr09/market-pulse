from schemas.report import PostingEvidence, SkillRecommendation
from utils.dashboard_metrics import top_employer_postings, top_skill_postings


def test_top_employers_count_unique_report_evidence() -> None:
    evidence = [
        PostingEvidence(posting_id="job-1", title="Analyst", company="Acme"),
        PostingEvidence(posting_id="job-2", title="Analyst", company="ACME"),
        PostingEvidence(posting_id="job-2", title="Analyst", company="Acme"),
        PostingEvidence(posting_id="job-3", title="Analyst", company="Beta"),
        PostingEvidence(posting_id="job-4", title="Analyst"),
    ]

    rows = top_employer_postings(evidence)

    assert [(row.name, row.count, row.posting_ids) for row in rows] == [
        ("Acme", 2, ("job-1", "job-2")),
        ("Beta", 1, ("job-3",)),
    ]


def test_top_skill_counts_are_unique_and_limited_to_report_evidence() -> None:
    evidence = [
        PostingEvidence(posting_id="job-1", title="Analyst"),
        PostingEvidence(posting_id="job-2", title="Analyst"),
        PostingEvidence(posting_id="job-3", title="Analyst"),
    ]
    analysis = {
        "skills": [
            {
                "skill": "Python",
                "evidence_count": 2,
                "evidence_posting_ids": ["job-1", "job-1", "job-2"],
            },
            {
                "skill": "SQL",
                "evidence_count": 2,
                "evidence_posting_ids": ["job-2", "missing-job"],
            },
        ]
    }
    recommendations = [
        SkillRecommendation(skill="Python", evidence_count=2),
        SkillRecommendation(skill="SQL", evidence_count=2),
    ]

    rows, warnings = top_skill_postings(analysis, evidence, recommendations)

    assert [(row.name, row.count, row.posting_ids) for row in rows] == [
        ("Python", 2, ("job-1", "job-2")),
        ("SQL", 1, ("job-2",)),
    ]
    assert len(warnings) == 2
