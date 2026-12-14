"""Job search API tools for the Job Finder Agent — Member 2.

Placeholder module for JSearch / Adzuna API integration and deduplication.
"""

from shared.schemas import JobData


def search_jobs(role: str, location: str) -> list[JobData]:
    """Search for real job listings matching the preferred role and location.

    Args:
        role: Target job title or role.
        location: Preferred job location.

    Returns:
        List of structured JobData records.
    """
    raise NotImplementedError("Job search integration is owned by Member 2.")
