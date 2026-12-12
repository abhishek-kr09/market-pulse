import re
from typing import Any


SKILL_ALIASES = {
    "AWS": ("aws", "amazon web services"),
    "Azure": ("azure", "microsoft azure"),
    "C#": ("c#", "c sharp"),
    "C++": ("c++", "cpp"),
    "Docker": ("docker",),
    "Excel": ("excel", "microsoft excel"),
    "GCP": ("gcp", "google cloud platform"),
    "Git": ("git", "github", "gitlab"),
    "Java": ("java",),
    "JavaScript": ("javascript", "js"),
    "Kubernetes": ("kubernetes", "k8s"),
    "Machine Learning": ("machine learning", "ml models"),
    "MongoDB": ("mongodb", "mongo db"),
    "MySQL": ("mysql", "my sql"),
    "Node.js": ("node.js", "nodejs"),
    "Power BI": ("power bi", "powerbi"),
    "PostgreSQL": ("postgresql", "postgres", "postgre sql"),
    "Python": ("python",),
    "React": ("react.js", "reactjs", "react"),
    "Spark": ("apache spark", "spark"),
    "SQL": ("sql", "structured query language"),
    "Tableau": ("tableau",),
    "TypeScript": ("typescript", "ts"),
}


def _compile_pattern(aliases: tuple[str, ...]) -> re.Pattern[str]:
    alternatives = "|".join(
        re.escape(alias).replace(r"\ ", r"\s+") for alias in aliases
    )
    return re.compile(
        rf"(?<![A-Za-z0-9])(?:{alternatives})(?![A-Za-z0-9])",
        re.IGNORECASE,
    )


SKILL_PATTERNS = {
    skill: _compile_pattern(aliases)
    for skill, aliases in SKILL_ALIASES.items()
}


def extract_skills(posting: dict[str, Any]) -> set[str]:
    text = " ".join(
        str(posting.get(field) or "")
        for field in ("title", "description", "category")
    )
    return {
        skill
        for skill, pattern in SKILL_PATTERNS.items()
        if pattern.search(text)
    }
