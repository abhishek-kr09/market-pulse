from state import ScoutState


MINIMUM_POSTINGS = 20
MAX_BROADENING_ATTEMPTS = 2


def check_postings_node(state: ScoutState) -> dict[str, object]:
    posting_count = len(state.get("jobs", []))
    retry_count = state.get("retry_count", 0)
    if posting_count >= MINIMUM_POSTINGS:
        return {"status": "sufficient_postings"}

    if retry_count < MAX_BROADENING_ATTEMPTS:
        return {
            "retry_count": retry_count + 1,
            "status": "insufficient_postings",
        }
    return {"status": "analysis_ready_limited"}
