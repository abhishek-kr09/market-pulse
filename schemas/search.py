from typing import ClassVar

from pydantic import BaseModel, ConfigDict, Field, field_validator


ADZUNA_COUNTRY_CODES = {
    "at",
    "au",
    "be",
    "br",
    "ca",
    "ch",
    "de",
    "es",
    "fr",
    "gb",
    "in",
    "it",
    "mx",
    "nl",
    "nz",
    "pl",
    "sg",
    "za",
    "us",
}


class SearchPlan(BaseModel):
    model_config = ConfigDict(extra="forbid")

    country_codes: ClassVar[set[str]] = ADZUNA_COUNTRY_CODES

    title_variations: list[str] = Field(
        min_length=1,
        max_length=8,
        description="Distinct, relevant title or keyword searches for the role.",
    )
    location: str = Field(min_length=1)
    country_code: str = Field(
        description="Two-letter Adzuna market code, for example us or in."
    )
    max_days_old: int = Field(default=30, ge=1, le=365)
    target_postings: int = Field(default=100, ge=1, le=250)

    @field_validator("title_variations")
    @classmethod
    def normalize_title_variations(cls, values: list[str]) -> list[str]:
        unique: list[str] = []
        seen: set[str] = set()
        for value in values:
            title = value.strip()
            normalized = title.casefold()
            if title and normalized not in seen:
                unique.append(title)
                seen.add(normalized)
        if not unique:
            raise ValueError("At least one non-empty title variation is required")
        return unique

    @field_validator("location")
    @classmethod
    def normalize_location(cls, value: str) -> str:
        location = value.strip()
        if not location:
            raise ValueError("location cannot be empty")
        return location

    @field_validator("country_code")
    @classmethod
    def validate_country_code(cls, value: str) -> str:
        country_code = value.strip().lower()
        if country_code not in ADZUNA_COUNTRY_CODES:
            raise ValueError(
                f"Unsupported Adzuna country code: {country_code}"
            )
        return country_code
