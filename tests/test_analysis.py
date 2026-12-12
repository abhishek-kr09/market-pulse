from nodes.analysis import analyze_postings
from utils.deduplication import deduplicate_jobs


def test_analysis_batches_large_input_and_counts_each_skill_per_posting() -> None:
    postings = [
        {
            "id": f"job-{index}",
            "evidence_id": f"adzuna:in:job-{index}",
            "title": "Data Analyst",
            "description": "Python, Python; PostgreSQL and Postgres; SQL SQL",
            "salary_min": 60000 + index,
            "salary_max": 80000 + index,
            "salary_currency": "INR",
            "salary_period": "yearly",
        }
        for index in range(201)
    ]

    analysis = analyze_postings(postings, requested_currency="INR")

    assert analysis["postings_analyzed"] == 201
    assert analysis["batch_count"] == 2
    assert analysis["compensation"]["disclosed_postings"] == 201
    assert analysis["compensation"]["comparable_postings"] == 201
    skill_counts = {item["skill"]: item["evidence_count"] for item in analysis["skills"]}
    assert skill_counts["Python"] == 201
    assert skill_counts["PostgreSQL"] == 201
    assert skill_counts["SQL"] == 201


def test_unknown_salary_period_is_not_used_as_zero_or_comparable() -> None:
    analysis = analyze_postings(
        [
            {
                "id": "salary-unknown-period",
                "title": "Engineer",
                "salary_min": 50000,
                "salary_max": 70000,
                "salary_currency": "USD",
            },
            {"id": "salary-missing", "title": "Engineer"},
        ]
    )

    compensation = analysis["compensation"]
    assert compensation["disclosed_postings"] == 1
    assert compensation["disclosure_percentage"] == 50.0
    assert compensation["comparable_postings"] == 0
    assert compensation["unstandardized_postings"] == 1
    assert compensation["groups"] == []


def test_deduplication_uses_adzuna_ids() -> None:
    postings = [
        {"source": "Adzuna", "country_code": "in", "id": "123", "title": "Analyst"},
        {
            "source": "Adzuna",
            "country_code": "in",
            "id": "123",
            "title": "Analyst (duplicate)",
        },
        {"source": "Adzuna", "country_code": "in", "id": "456", "title": "Analyst"},
    ]

    result = deduplicate_jobs(postings)

    assert len(result) == 2
    assert all(item["evidence_id"] for item in result)
