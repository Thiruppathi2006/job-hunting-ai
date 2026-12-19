"""Unit tests for Agent 02 — Job Finder Agent (Member 2)."""

from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import patch

import pytest
import requests

from job_finder.agent import find_jobs, job_finder_agent
from job_finder.tools import deduplicate_jobs, search_jobs
from shared.config import settings
from shared.schemas import JobData


def _mock_response(
    status_code: int = 200,
    json_data: object = None,
    json_error: bool = False,
    text: str = "",
) -> SimpleNamespace:
    """Create a mock `requests.Response`-like object."""
    def _json() -> object:
        if json_error:
            raise ValueError("Invalid JSON")
        return json_data

    return SimpleNamespace(status_code=status_code, json=_json, text=text)


def _sample_api_item(**overrides: object) -> dict[str, object]:
    """Return a realistic JSearch API job item."""
    item: dict[str, object] = {
        "job_id": "jsearch-001",
        "job_title": "Backend Python Developer",
        "employer_name": "Acme Cloud",
        "job_city": "Bengaluru",
        "job_state": "KA",
        "job_country": "IN",
        "job_is_remote": False,
        "job_description": (
            "We are hiring a Backend Python Developer experienced in Python, "
            "FastAPI, PostgreSQL, and Docker."
        ),
        "job_required_skills": ["Python", "FastAPI"],
        "job_required_experience": {"required_experience_in_months": 24},
        "job_min_salary": 1200000,
        "job_max_salary": 1800000,
        "job_salary_currency": "INR",
        "job_salary_period": "YEAR",
        "job_apply_link": "https://example.com/apply/jsearch-001",
        "job_posted_at_datetime_utc": "2026-12-10T09:00:00.000Z",
    }
    item.update(overrides)
    return item


@patch("job_finder.tools.requests.get")
def test_search_jobs_success_and_query_params(mock_get: object) -> None:
    """search_jobs parses verified API fields and includes role, skills, and location."""
    mock_get.return_value = _mock_response(200, {"data": [_sample_api_item()]})

    results = find_jobs(
        role="Python Developer",
        location="Bengaluru",
        skills=["Python", "FastAPI", "PostgreSQL"],
        api_key="test-key",
    )

    assert len(results) == 1
    job = results[0]
    assert isinstance(job, JobData)
    assert job.job_id == "jsearch-001"
    assert job.title == "Backend Python Developer"
    assert job.company == "Acme Cloud"
    assert job.location == "Bengaluru, KA, IN"
    assert "Python" in job.required_skills
    assert "FastAPI" in job.required_skills
    assert "PostgreSQL" in job.required_skills
    assert "Docker" in job.required_skills
    assert job.experience_requirements == "2+ years"
    assert job.salary == "INR 1,200,000 - 1,800,000 / year"
    assert job.apply_url == "https://example.com/apply/jsearch-001"
    assert job.posted_date == "2026-12-10T09:00:00.000Z"

    called_url = mock_get.call_args.args[0]
    called_headers = mock_get.call_args.kwargs["headers"]
    called_params = mock_get.call_args.kwargs["params"]

    assert called_url == f"https://{settings.jsearch_api_host}/search-v2"
    assert called_headers == {
        "X-RapidAPI-Key": "test-key",
        "X-RapidAPI-Host": settings.jsearch_api_host,
    }
    assert "Python Developer" in called_params["query"]
    assert "Bengaluru" in called_params["query"]
    assert called_params["country"] == "in"


def test_empty_role_raises_value_error() -> None:
    """An empty job role raises ValueError before making any API call."""
    with pytest.raises(ValueError, match="preferred job role"):
        search_jobs(role="   ", location="Remote", api_key="test-key")


@patch("job_finder.tools.requests.get")
def test_missing_api_credentials_raises_value_error(mock_get: object) -> None:
    """Missing JSEARCH_API_KEY raises ValueError and never calls requests.get."""
    with pytest.raises(ValueError, match="JSEARCH_API_KEY is not configured"):
        search_jobs(role="Python Developer", location="Remote", api_key="")
    mock_get.assert_not_called()


@patch("job_finder.tools.requests.get")
def test_invalid_api_credentials_raises_permission_error(mock_get: object) -> None:
    """HTTP 401/403 from JSearch raises PermissionError."""
    mock_get.return_value = _mock_response(403, {"message": "Forbidden"})
    with pytest.raises(PermissionError, match="rejected the provided credentials"):
        search_jobs(role="Python Developer", location="Remote", api_key="bad-key")


@patch("job_finder.tools.requests.get")
def test_search_jobs_v2_nested_jobs_payload(mock_get: object) -> None:
    """search_jobs supports JSearch /search-v2 nested data.jobs response shape."""
    v2_item = {
        "job_id": "v2-001",
        "job_title": "Python AI Engineer",
        "employer_name": "TechIndia",
        "job_location": "Hyderabad, Telangana",
        "job_description": "Build FastAPI and Python services.",
        "job_salary_string": "₹12L - ₹18L",
        "job_posted_at": "2 days ago",
        "job_apply_link": "https://example.com/v2-001",
    }
    mock_get.return_value = _mock_response(
        200, {"status": "OK", "data": {"jobs": [v2_item], "cursor": None}}
    )

    results = search_jobs(role="Python AI Engineer", location="Hyderabad", api_key="secret-test-key")
    assert len(results) == 1
    assert results[0].job_id == "v2-001"
    assert results[0].location == "Hyderabad, Telangana"
    assert results[0].salary == "₹12L - ₹18L"
    assert results[0].posted_date == "2 days ago"


@patch("job_finder.tools.requests.get")
def test_404_error_includes_safe_diagnostics_without_api_key(mock_get: object) -> None:
    """HTTP 404 error includes URL, host, and truncated body, never the API key."""
    secret_key = "super-secret-rapidapi-key"
    mock_get.return_value = _mock_response(
        404,
        text='{"message":"Endpoint does not exist"}',
    )

    with pytest.raises(RuntimeError) as exc_info:
        search_jobs(role="Python Developer", api_key=secret_key)

    msg = str(exc_info.value)
    assert "HTTP 404" in msg
    assert "/search-v2" in msg
    assert settings.jsearch_api_host in msg
    assert "Endpoint does not exist" in msg
    assert secret_key not in msg


@patch("job_finder.tools.requests.get")
def test_rate_limit_and_server_errors(mock_get: object) -> None:
    """HTTP 429 and 500 responses raise RuntimeError."""
    mock_get.return_value = _mock_response(429, {})
    with pytest.raises(RuntimeError, match="rate limit"):
        search_jobs(role="Python Developer", api_key="test-key")

    mock_get.return_value = _mock_response(500, {})
    with pytest.raises(RuntimeError, match="HTTP 500"):
        search_jobs(role="Python Developer", api_key="test-key")


@patch("job_finder.tools.requests.get")
def test_network_timeout_and_request_error(mock_get: object) -> None:
    """Timeouts and network errors raise TimeoutError and RuntimeError."""
    mock_get.side_effect = requests.Timeout("timed out")
    with pytest.raises(TimeoutError, match="timed out"):
        search_jobs(role="Python Developer", api_key="test-key")

    mock_get.side_effect = requests.ConnectionError("dns failure")
    with pytest.raises(RuntimeError, match="Network error"):
        search_jobs(role="Python Developer", api_key="test-key")


@patch("job_finder.tools.requests.get")
def test_empty_search_results_returns_empty_list(mock_get: object) -> None:
    """Empty `data` list from JSearch returns `[]`."""
    mock_get.return_value = _mock_response(200, {"data": []})
    results = search_jobs(role="Rare Role", location="Nowhere", api_key="test-key")
    assert results == []


@patch("job_finder.tools.requests.get")
def test_missing_optional_fields_not_invented(mock_get: object) -> None:
    """Missing salary, URL, date, and experience remain None; remote fallback works."""
    sparse_item = {
        "job_id": "jsearch-002",
        "job_title": "Data Analyst",
        "employer_name": "DataCorp",
        "job_is_remote": True,
        "job_description": "Analyze business metrics using SQL.",
    }
    mock_get.return_value = _mock_response(200, {"data": [sparse_item]})

    results = search_jobs(role="Data Analyst", api_key="test-key")
    assert len(results) == 1
    job = results[0]
    assert job.location == "Remote"
    assert job.salary is None
    assert job.apply_url is None
    assert job.posted_date is None
    assert job.experience_requirements is None
    assert job.required_skills == ["SQL"]


@patch("job_finder.tools.requests.get")
def test_duplicate_job_listings_are_removed(mock_get: object) -> None:
    """Duplicate listings by job_id or (title, company, location) are deduplicated."""
    first = _sample_api_item(job_id="id-1")
    dup_by_id = _sample_api_item(job_id="id-1")
    dup_by_signature = _sample_api_item(job_id="id-2")
    distinct = _sample_api_item(job_id="id-3", employer_name="Other Corp")

    mock_get.return_value = _mock_response(
        200, {"data": [first, dup_by_id, dup_by_signature, distinct]}
    )

    results = search_jobs(role="Backend Python Developer", api_key="test-key")
    assert [j.job_id for j in results] == ["id-1", "id-3"]


def test_deduplicate_jobs_helper() -> None:
    """deduplicate_jobs preserves first-seen order and removes duplicates."""
    j1 = JobData(job_id="1", title="Dev", company="A", location="NY", description="d1")
    j2 = JobData(job_id="2", title="dev", company="a", location="ny", description="d2")
    j3 = JobData(job_id="3", title="Dev", company="B", location="NY", description="d3")
    assert [j.job_id for j in deduplicate_jobs([j1, j2, j3])] == ["1", "3"]


@patch("job_finder.tools.requests.get")
def test_invalid_json_or_payload_raises_value_error(mock_get: object) -> None:
    """Malformed JSON or unexpected response structure raises ValueError."""
    mock_get.return_value = _mock_response(200, json_error=True)
    with pytest.raises(ValueError, match="invalid JSON"):
        search_jobs(role="Python Developer", api_key="test-key")

    mock_get.return_value = _mock_response(200, {"unexpected": []})
    with pytest.raises(ValueError, match="Unexpected response structure"):
        search_jobs(role="Python Developer", api_key="test-key")


def test_adk_job_finder_agent_configuration() -> None:
    """Verify job_finder_agent is configured cleanly for Google ADK."""
    assert job_finder_agent.name == "job_finder_agent"
    assert job_finder_agent.model == settings.gemini_model
    assert job_finder_agent.output_schema == list[JobData]
    assert job_finder_agent.output_key == "job_listings"
    assert search_jobs in job_finder_agent.tools
