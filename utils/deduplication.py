from collections.abc import Iterable
from hashlib import sha256
from typing import Any
from urllib.parse import urlsplit, urlunsplit


def _normalized_url(value: str) -> str:
    parts = urlsplit(value.strip())
    return urlunsplit(
        (parts.scheme.lower(), parts.netloc.lower(), parts.path.rstrip("/"), "", "")
    )


def _identity(posting: dict[str, Any]) -> tuple[str, ...]:
    source = str(posting.get("source") or "").casefold()
    country = str(posting.get("country_code") or "").casefold()
    posting_id = str(posting.get("id") or "").strip()
    if posting_id:
        return ("id", source, country, posting_id)

    url = str(posting.get("url") or "").strip()
    if url:
        return ("url", _normalized_url(url))

    return (
        "details",
        str(posting.get("title") or "").strip().casefold(),
        str(posting.get("company") or "").strip().casefold(),
        str(posting.get("location") or "").strip().casefold(),
    )


def deduplicate_jobs(
    postings: Iterable[dict[str, Any]],
) -> list[dict[str, Any]]:
    unique: list[dict[str, Any]] = []
    seen: set[tuple[str, ...]] = set()
    for posting in postings:
        identity = _identity(posting)
        if identity in seen:
            continue
        seen.add(identity)
        normalized = dict(posting)
        if not normalized.get("evidence_id"):
            normalized["evidence_id"] = (
                f"{identity[1]}:{identity[2]}:{identity[3]}"
                if identity[0] == "id"
                else sha256("\0".join(identity).encode("utf-8")).hexdigest()
            )
        unique.append(normalized)
    return unique
