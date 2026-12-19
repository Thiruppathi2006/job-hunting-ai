"""Job search API tools for Agent 02 — Job Finder (Member 2).

Integrates with the JSearch API (RapidAPI) to retrieve real, currently
available job listings, normalize them into `shared.schemas.JobData`, and
deduplicate results without inventing missing fields.
"""

from __future__ import annotations

import logging
import re
from typing import Any, Optional

import requests

from shared.config import settings
from shared.schemas import JobData

logger = logging.getLogger(__name__)
DEFAULT_TIMEOUT_SECONDS = 15

# Curated technical skills used only to extract skills explicitly present
# in the API-returned job description or qualifications.
KNOWN_SKILLS: tuple[str, ...] = (
    "Python",
    "Java",
    "JavaScript",
    "TypeScript",
    "Go",
    "Rust",
    "C++",
    "C#",
    "SQL",
    "PostgreSQL",
    "MySQL",
    "MongoDB",
    "Redis",
    "FastAPI",
    "Django",
    "Flask",
    "React",
    "Next.js",
    "Node.js",
    "Docker",
    "Kubernetes",
    "AWS",
    "GCP",
    "Azure",
    "Terraform",
    "Git",
    "CI/CD",
    "Pytest",
    "Pandas",
    "NumPy",
    "Scikit-learn",
    "TensorFlow",
    "PyTorch",
    "Streamlit",
    "Pydantic",
    "REST",
    "GraphQL",
)


def _format_location(raw: dict[str, Any]) -> Optional[str]:
    """Build a clean location string from JSearch location fields."""
    parts = [
        str(raw[k]).strip()
        for k in ("job_city", "job_state", "job_country")
        if raw.get(k) and str(raw[k]).strip()
    ]
    if parts:
        return ", ".join(parts)
    job_loc = raw.get("job_location")
    if isinstance(job_loc, str) and job_loc.strip():
        return job_loc.strip()
    if raw.get("job_is_remote") is True:
        return "Remote"
    return None


def _format_salary(raw: dict[str, Any]) -> Optional[str]:
    """Format salary range from JSearch salary fields if present."""
    min_sal = raw.get("job_min_salary")
    max_sal = raw.get("job_max_salary")
    currency = raw.get("job_salary_currency") or ""
    period = raw.get("job_salary_period") or ""

    if min_sal is None and max_sal is None:
        sal_str = raw.get("job_salary_string")
        if isinstance(sal_str, str) and sal_str.strip():
            return sal_str.strip()
        return None

    def _fmt(val: Any) -> str:
        try:
            num = float(val)
            return f"{int(num):,}" if num.is_integer() else f"{num:,.2f}"
        except (TypeError, ValueError):
            return str(val)

    if min_sal is not None and max_sal is not None:
        amount = f"{_fmt(min_sal)} - {_fmt(max_sal)}"
    else:
        amount = _fmt(min_sal if min_sal is not None else max_sal)

    prefix = f"{currency} " if currency else ""
    suffix = f" / {period.lower()}" if period else ""
    return f"{prefix}{amount}{suffix}".strip()


def _format_experience(raw: dict[str, Any]) -> Optional[str]:
    """Extract experience requirement from JSearch `job_required_experience`."""
    exp = raw.get("job_required_experience")
    if not isinstance(exp, dict):
        return None

    months = exp.get("required_experience_in_months")
    if isinstance(months, (int, float)) and months > 0:
        years = months / 12.0
        if years.is_integer():
            return f"{int(years)}+ years"
        return f"{years:.1f}+ years"

    if exp.get("no_experience_required") is True:
        return "Entry-level (no prior experience required)"

    return None


def _extract_skills_from_api_item(raw: dict[str, Any], description: str) -> list[str]:
    """Collect required skills from API fields and explicit description text."""
    seen: set[str] = set()
    skills: list[str] = []

    api_skills = raw.get("job_required_skills")
    if isinstance(api_skills, list):
        for item in api_skills:
            if isinstance(item, str) and (cleaned := item.strip()):
                key = cleaned.lower()
                if key not in seen:
                    seen.add(key)
                    skills.append(cleaned)

    highlights = raw.get("job_highlights")
    qual_text = ""
    if isinstance(highlights, dict):
        quals = highlights.get("Qualifications")
        if isinstance(quals, list):
            qual_text = " ".join(str(q) for q in quals)

    combined_text = f"{description}\n{qual_text}"
    for skill in KNOWN_SKILLS:
        if skill.lower() in seen:
            continue
        pattern = rf"(?<![A-Za-z0-9]){re.escape(skill)}(?![A-Za-z0-9])"
        if re.search(pattern, combined_text, flags=re.IGNORECASE):
            seen.add(skill.lower())
            skills.append(skill)

    return skills


def _parse_jsearch_item(raw: dict[str, Any]) -> Optional[JobData]:
    """Convert a single JSearch result dictionary into `JobData`, or None if invalid."""
    if not isinstance(raw, dict):
        return None

    title = (raw.get("job_title") or "").strip()
    company = (raw.get("employer_name") or "").strip()
    description = (raw.get("job_description") or "").strip()

    if not title or not company or not description:
        return None

    job_id = str(raw.get("job_id") or "").strip()
    if not job_id:
        job_id = f"{company.lower()}::{title.lower()}"

    posted_date = raw.get("job_posted_at_datetime_utc") or raw.get("job_posted_at")
    if isinstance(posted_date, str):
        posted_date = posted_date.strip() or None
    else:
        posted_date = None

    apply_url = raw.get("job_apply_link")
    if isinstance(apply_url, str):
        apply_url = apply_url.strip() or None
    else:
        apply_url = None

    return JobData(
        job_id=job_id,
        title=title,
        company=company,
        location=_format_location(raw),
        description=description,
        required_skills=_extract_skills_from_api_item(raw, description),
        experience_requirements=_format_experience(raw),
        salary=_format_salary(raw),
        apply_url=apply_url,
        posted_date=posted_date,
    )


def deduplicate_jobs(jobs: list[JobData]) -> list[JobData]:
    """Remove duplicate job listings by `job_id` and normalized `(title, company, location)`."""
    seen_ids: set[str] = set()
    seen_signatures: set[tuple[str, str, str]] = set()
    unique: list[JobData] = []

    for job in jobs:
        sig = (
            job.title.strip().lower(),
            job.company.strip().lower(),
            (job.location or "").strip().lower(),
        )
        if job.job_id in seen_ids or sig in seen_signatures:
            continue
        seen_ids.add(job.job_id)
        seen_signatures.add(sig)
        unique.append(job)

    return unique


def search_jobs(
    role: str,
    location: str = "",
    skills: Optional[list[str]] = None,
    num_results: int = 10,
    country: str = "in",
    api_key: Optional[str] = None,
    api_host: Optional[str] = None,
    timeout: int = DEFAULT_TIMEOUT_SECONDS,
) -> list[JobData]:
    """Search for real, currently available job listings via the JSearch API.

    Args:
        role: Target job title or role (required).
        location: Preferred job location (city, state, country, or 'Remote').
        skills: Optional list of relevant skills to refine the search query.
        num_results: Maximum number of deduplicated listings to return.
        country: Two-letter ISO country code for JSearch (defaults to `'in'`).
        api_key: Optional RapidAPI key override (defaults to `settings.jsearch_api_key`).
        api_host: Optional RapidAPI host override (defaults to `settings.jsearch_api_host`).
        timeout: HTTP request timeout in seconds.

    Returns:
        Deduplicated list of verified `JobData` records from JSearch.

    Raises:
        ValueError: If `role` is empty, API credentials are missing/invalid, or
            the API returns malformed JSON.
        PermissionError: If the JSearch API rejects the credentials (401/403).
        TimeoutError: If the API request times out.
        RuntimeError: On rate limits, HTTP failures, or network errors.
    """
    clean_role = (role or "").strip()
    if not clean_role:
        raise ValueError("A preferred job role must be provided to search for jobs.")

    resolved_key = (api_key if api_key is not None else settings.jsearch_api_key).strip()
    resolved_host = (api_host if api_host is not None else settings.jsearch_api_host).strip()

    if not resolved_key:
        raise ValueError(
            "JSEARCH_API_KEY is not configured. Please add your RapidAPI JSearch key "
            "to the .env file before searching for live jobs."
        )

    query_parts = [clean_role]
    if skills:
        top_skills = [s.strip() for s in skills if s and s.strip()][:3]
        if top_skills:
            query_parts.append(" ".join(top_skills))
    clean_location = (location or "").strip()
    if clean_location:
        query_parts.append(f"in {clean_location}")

    query = " ".join(query_parts)
    url = f"https://{resolved_host}/search-v2"
    headers = {
        "X-RapidAPI-Key": resolved_key,
        "X-RapidAPI-Host": resolved_host,
    }
    params = {
        "query": query,
        "page": "1",
        "num_pages": "1",
        "country": (country or "in").strip().lower(),
    }

    try:
        response = requests.get(url, headers=headers, params=params, timeout=timeout)
    except requests.Timeout as exc:
        raise TimeoutError(
            f"JSearch API request timed out after {timeout} seconds."
        ) from exc
    except requests.RequestException as exc:
        raise RuntimeError(
            "Network error occurred while contacting the JSearch API."
        ) from exc

    raw_body_snippet = str(getattr(response, "text", "") or "")[:300].strip()
    logger.debug(
        "JSearch request url=%s host=%s status=%s body=%s",
        url,
        resolved_host,
        response.status_code,
        raw_body_snippet,
    )

    if response.status_code in (401, 403):
        raise PermissionError(
            "JSearch API rejected the provided credentials (HTTP "
            f"{response.status_code}) at {url}. Check JSEARCH_API_KEY and JSEARCH_API_HOST in .env."
        )
    if response.status_code == 429:
        raise RuntimeError(
            f"JSearch API rate limit exceeded (HTTP 429) at {url}. Please retry later."
        )
    if response.status_code != 200:
        detail = f" Response: {raw_body_snippet}" if raw_body_snippet else ""
        raise RuntimeError(
            f"JSearch API request failed with HTTP {response.status_code} "
            f"(host={resolved_host}, url={url}).{detail}"
        )

    try:
        payload = response.json()
    except ValueError as exc:
        raise ValueError("JSearch API returned invalid JSON.") from exc

    if not isinstance(payload, dict) or "data" not in payload:
        raise ValueError("Unexpected response structure from JSearch API.")

    data_field = payload.get("data")
    if isinstance(data_field, dict) and isinstance(data_field.get("jobs"), list):
        raw_items = data_field["jobs"]
    elif isinstance(data_field, list):
        raw_items = data_field
    else:
        raise ValueError(
            "JSearch API 'data' field must be a list or a dict containing 'jobs'."
        )

    parsed = [
        job
        for item in raw_items
        if (job := _parse_jsearch_item(item)) is not None
    ]
    deduped = deduplicate_jobs(parsed)
    return deduped[: max(1, num_results)] if num_results > 0 else []
