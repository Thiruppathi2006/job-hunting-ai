"""Job Finder Agent (Agent 02) — Member 2.

Defines the Google ADK `job_finder_agent` and helper function to search for
real, currently available job listings via `job_finder.tools.search_jobs`.
"""

from __future__ import annotations

from typing import Optional

from google.adk.agents import LlmAgent
from google.genai import types

from job_finder.tools import search_jobs
from shared.config import settings
from shared.schemas import JobData

JOB_FINDER_INSTRUCTION = """
You are the Job Finder Agent (Agent 02) in a multi-agent job hunting system.

Your task is to retrieve real, currently available job listings based on the
candidate's preferred job role, preferred location, and relevant skills.

Workflow:
1. ALWAYS call `search_jobs(role=..., location=..., skills=...)` to query the
   live JSearch job API.
2. Return ONLY the verified `JobData` listings returned by `search_jobs`.
3. If `search_jobs` returns an empty list, return `[]`.
4. If `search_jobs` raises an error (for example, missing or invalid API
   credentials, rate limit, or timeout), report the error clearly instead of
   fabricating fallback listings.

Strict rules:
- NEVER invent job titles, companies, salaries, descriptions, or application URLs.
- Preserve all fields returned by the API without embellishment.
""".strip()


job_finder_agent = LlmAgent(
    name="job_finder_agent",
    model=settings.gemini_model,
    description=(
        "Searches real, currently available job listings by role, location, "
        "and relevant skills using the JSearch API and returns structured JobData."
    ),
    instruction=JOB_FINDER_INSTRUCTION,
    tools=[search_jobs],
    output_schema=list[JobData],
    output_key="job_listings",
    generate_content_config=types.GenerateContentConfig(temperature=0.0),
)


def find_jobs(
    role: str,
    location: str = "",
    skills: Optional[list[str]] = None,
    num_results: int = 10,
    api_key: Optional[str] = None,
) -> list[JobData]:
    """Retrieve deduplicated, verified job listings for a target role and location.

    Args:
        role: Preferred job title or role.
        location: Preferred location (city, state, country, or 'Remote').
        skills: Optional relevant skills to refine the search query.
        num_results: Maximum number of job listings to return.
        api_key: Optional JSearch API key override (defaults to settings).

    Returns:
        List of verified `JobData` objects.
    """
    return search_jobs(
        role=role,
        location=location,
        skills=skills,
        num_results=num_results,
        api_key=api_key,
    )
