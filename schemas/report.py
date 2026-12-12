import re
from datetime import datetime
from enum import Enum

from pydantic import BaseModel, ConfigDict, Field, field_validator

from state import HiringRequest


class ConfidenceLevel(str, Enum):
    HIGH = "High"
    MEDIUM = "Medium"
    LOW = "Low"


class HiringOutlookLabel(str, Enum):
    FAVOURABLE = "Favourable"
    COMPETITIVE = "Competitive"
    HARD_TO_FILL = "Hard to fill"


class EvidenceInsight(BaseModel):
    model_config = ConfigDict(extra="forbid")

    dimension: str
    title: str
    finding: str
    evidence_count: int = Field(ge=0)
    confidence: ConfidenceLevel
    evidence_posting_ids: list[str]


class SalaryStatistics(BaseModel):
    model_config = ConfigDict(extra="forbid")

    currency: str
    period: str = "annualized"
    postings_with_comparable_salary: int = Field(ge=0)
    minimum: float | None = Field(default=None, ge=0)
    maximum: float | None = Field(default=None, ge=0)
    median: float | None = Field(default=None, ge=0)
    middle_50_percent_minimum: float | None = Field(default=None, ge=0)
    middle_50_percent_maximum: float | None = Field(default=None, ge=0)
    median_basis: str
    evidence_posting_ids: list[str]


class CompensationSummary(BaseModel):
    model_config = ConfigDict(extra="forbid")

    disclosed_postings: int = Field(ge=0)
    comparable_postings: int = Field(ge=0)
    unstandardized_postings: int = Field(ge=0)
    disclosure_percentage: float | None = Field(default=None, ge=0, le=100)
    requested_currency: str | None = None
    salary_statistics: list[SalaryStatistics]
    assumptions: list[str]


class SuggestedSalaryBand(BaseModel):
    model_config = ConfigDict(extra="forbid")

    minimum: float = Field(ge=0)
    maximum: float = Field(ge=0)
    currency: str
    period: str = "annualized"
    basis: str


class SkillRecommendation(BaseModel):
    model_config = ConfigDict(extra="forbid")

    skill: str
    evidence_count: int = Field(ge=0)


class Recommendations(BaseModel):
    model_config = ConfigDict(extra="forbid")

    suggested_job_title: str | None = None
    suggested_salary_band: SuggestedSalaryBand | None = None
    salary_band_limitation: str | None = None
    top_skills: list[SkillRecommendation]


class HiringOutlook(BaseModel):
    model_config = ConfigDict(extra="forbid")

    label: HiringOutlookLabel
    reasoning: str = Field(min_length=1, max_length=400)
    confidence: ConfidenceLevel


class RunNotes(BaseModel):
    model_config = ConfigDict(extra="forbid")

    questions_asked: list[str]
    answers_received: dict[str, str]
    postings_analyzed: int = Field(ge=0)
    assumptions: list[str]


class PostingEvidence(BaseModel):
    model_config = ConfigDict(extra="forbid")

    posting_id: str
    title: str
    company: str | None = None
    location: str | None = None
    posted_at: str | None = None
    url: str | None = None


class MarketReport(BaseModel):
    model_config = ConfigDict(extra="forbid")

    report_title: str = "Market Pulse — Talent Market Scout"
    generated_at: datetime
    request: HiringRequest
    summary: str
    insights: list[EvidenceInsight]
    compensation: CompensationSummary
    recommendations: Recommendations
    hiring_outlook: HiringOutlook
    run_notes: RunNotes
    evidence: list[PostingEvidence]

    @field_validator("summary")
    @classmethod
    def summary_has_two_or_three_sentences(cls, value: str) -> str:
        summary = value.strip()
        sentences = [
            sentence
            for sentence in re.split(r"(?<=[.!?])\s+", summary)
            if sentence.strip()
        ]
        if not 2 <= len(sentences) <= 3:
            raise ValueError("summary must contain two or three sentences")
        return summary


class MarketSummaryDraft(BaseModel):
    model_config = ConfigDict(extra="forbid")

    summary: str = Field(
        min_length=40,
        description="A grounded two- or three-sentence market snapshot.",
    )

    @field_validator("summary")
    @classmethod
    def summary_has_two_or_three_sentences(cls, value: str) -> str:
        summary = value.strip()
        sentences = [
            sentence
            for sentence in re.split(r"(?<=[.!?])\s+", summary)
            if sentence.strip()
        ]
        if not 2 <= len(sentences) <= 3:
            raise ValueError("summary must contain two or three sentences")
        return summary
