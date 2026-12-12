from __future__ import annotations

from typing import TypedDict

from pydantic import BaseModel, ConfigDict, field_validator


class HiringRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    job_role: str | None = None
    location: str | None = None
    experience_level: str | None = None
    work_mode: str | None = None
    currency: str | None = None

    @field_validator("job_role", "location", "experience_level", mode="before")
    @classmethod
    def strip_text(cls, value: object) -> object:
        if isinstance(value, str):
            return value.strip() or None
        return value

    @field_validator("work_mode", mode="before")
    @classmethod
    def normalize_work_mode(cls, value: object) -> object:
        if not isinstance(value, str):
            return value
        normalized = value.strip().lower().replace("_", " ").replace("-", " ")
        aliases = {
            "in office": "on-site",
            "onsite": "on-site",
            "on site": "on-site",
            "remote": "remote",
            "hybrid": "hybrid",
        }
        if not normalized:
            return None
        if normalized not in aliases:
            raise ValueError("work_mode must be remote, hybrid, or on-site")
        return aliases[normalized]

    @field_validator("currency", mode="before")
    @classmethod
    def normalize_currency(cls, value: object) -> object:
        if value is None:
            return None
        if isinstance(value, str):
            currency = value.strip().upper()
            if not currency:
                return None
            if len(currency) != 3 or not currency.isalpha():
                raise ValueError("currency must be a three-letter code, such as USD")
            return currency
        return value


class ClarificationQuestion(TypedDict):
    field: str
    prompt: str


class ScoutState(TypedDict, total=False):
    request: dict[str, object]
    validated_request: dict[str, str | None]
    clarification_questions: list[ClarificationQuestion]
    questions_asked: list[ClarificationQuestion]
    clarification_rounds: int
    clarification_answers: dict[str, object]
    validation_errors: list[str]
    search_plan: dict[str, object]
    search_attempt: int
    retry_count: int
    search_history: list[dict[str, str | int]]
    jobs: list[dict[str, object]]
    market_analysis: dict[str, object]
    report_json: str
    report_markdown: str
    warnings: list[str]
    status: str
