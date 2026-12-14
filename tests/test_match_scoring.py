"""Unit tests for Agent 03 — Match & Scoring Agent (Member 1)."""

from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import MagicMock

from match_scoring.agent import evaluate_match, match_scoring_agent
from match_scoring.scoring import calculate_match_score
from shared.config import settings
from shared.schemas import (
    EducationEntry,
    JobData,
    MatchResult,
    ProjectEntry,
    ResumeData,
)


def _base_resume(**overrides: object) -> ResumeData:
    """Create a realistic baseline ResumeData fixture."""
    defaults: dict[str, object] = {
        "name": "Alex Rivera",
        "education": [
            EducationEntry(
                institution="State University",
                degree="B.S.",
                field_of_study="Computer Science",
                start_year="2019",
                end_year="2023",
            )
        ],
        "skills": ["Python", "FastAPI", "PostgreSQL", "Docker"],
        "projects": [
            ProjectEntry(
                name="API Gateway",
                description="Built a Python FastAPI service with PostgreSQL and Docker.",
                technologies=["Python", "FastAPI", "PostgreSQL", "Docker"],
            )
        ],
        "experience_level": "Mid-Level",
        "experience_years": 3.0,
        "work_experience": [],
        "certifications": [],
    }
    defaults.update(overrides)
    return ResumeData(**defaults)


def _base_job(**overrides: object) -> JobData:
    """Create a realistic baseline JobData fixture."""
    defaults: dict[str, object] = {
        "job_id": "job-101",
        "title": "Backend Python Engineer",
        "company": "Acme Tech",
        "location": "Remote",
        "description": (
            "We need a Backend Python Engineer with a B.S. in Computer Science "
            "who builds APIs using Python, FastAPI, PostgreSQL, and Docker."
        ),
        "required_skills": ["Python", "FastAPI", "PostgreSQL", "Docker"],
        "experience_requirements": "2+ years",
        "salary": "$110,000 - $130,000",
        "apply_url": "https://example.com/jobs/101",
        "posted_date": "2026-12-01",
    }
    defaults.update(overrides)
    return JobData(**defaults)


def test_perfect_skill_match() -> None:
    """Perfect match across skills, experience, projects, education, and tools scores 100."""
    result = calculate_match_score(_base_resume(), _base_job())
    assert result.job_id == "job-101"
    assert result.match_score == 100.0
    assert result.matching_skills == ["Python", "FastAPI", "PostgreSQL", "Docker"]
    assert result.missing_skills == []


def test_partial_skill_match() -> None:
    """Partial skill overlap identifies both matching and missing skills accurately."""
    resume = _base_resume(skills=["Python", "FastAPI"], projects=[])
    result = calculate_match_score(resume, _base_job())
    assert result.matching_skills == ["Python", "FastAPI"]
    assert result.missing_skills == ["PostgreSQL", "Docker"]
    assert 0.0 < result.match_score < 100.0


def test_no_skill_match() -> None:
    """Zero overlap in required skills produces empty matching_skills and full missing_skills."""
    resume = _base_resume(
        skills=["Java", "Spring Boot"],
        projects=[],
        experience_years=0.0,
        education=[],
    )
    result = calculate_match_score(resume, _base_job())
    assert result.matching_skills == []
    assert result.missing_skills == ["Python", "FastAPI", "PostgreSQL", "Docker"]
    assert result.match_score == 0.0


def test_experience_mismatch() -> None:
    """Candidate with fewer years than required receives a lower score than a qualified one."""
    junior_resume = _base_resume(experience_years=1.0)
    senior_job = _base_job(experience_requirements="5+ years")

    junior_result = calculate_match_score(junior_resume, senior_job)
    senior_result = calculate_match_score(_base_resume(experience_years=6.0), senior_job)

    assert junior_result.match_score < senior_result.match_score
    assert any("1.0 years vs 5.0+ years" in r for r in junior_result.reasons)


def test_missing_education_information() -> None:
    """Missing education is handled fairly and noted when job mentions a degree."""
    resume_no_edu = _base_resume(education=[])
    result = calculate_match_score(resume_no_edu, _base_job())

    assert result.match_score == 90.0
    assert any("education information is missing" in r.lower() for r in result.reasons)


def test_missing_job_requirements() -> None:
    """Job with no required_skills or experience_requirements applies neutral scoring without inventing."""
    sparse_job = _base_job(
        description="General software role.",
        required_skills=[],
        experience_requirements=None,
    )
    result = calculate_match_score(_base_resume(), sparse_job)

    assert 0.0 <= result.match_score <= 100.0
    assert result.matching_skills == []
    assert result.missing_skills == []
    assert any("did not specify required_skills" in r for r in result.reasons)
    assert any("did not specify experience requirements" in r for r in result.reasons)


def test_duplicate_skills_are_deduplicated() -> None:
    """Duplicate skills in resume or job listing are counted only once."""
    resume = _base_resume(skills=["Python", "python", "PYTHON", "FastAPI"])
    job = _base_job(required_skills=["Python", "python", "FastAPI", "FastAPI"])

    result = calculate_match_score(resume, job)
    assert len(result.matching_skills) == 2
    assert result.missing_skills == []


def test_case_insensitive_skill_comparison() -> None:
    """Uppercase/lowercase differences in skills still match cleanly."""
    resume = _base_resume(skills=["python", "FASTAPI", "postgresql", "DoCkEr"])
    job = _base_job(required_skills=["PYTHON", "FastAPI", "PostgreSQL", "docker"])

    result = calculate_match_score(resume, job)
    assert len(result.matching_skills) == 4
    assert result.missing_skills == []


def test_score_always_between_0_and_100() -> None:
    """Score is always bounded within [0.0, 100.0] across extreme inputs."""
    low = calculate_match_score(
        ResumeData(),
        _base_job(required_skills=["Rust", "Go", "Kubernetes"], experience_requirements="10+ years"),
    )
    high = calculate_match_score(_base_resume(experience_years=25.0), _base_job())

    assert 0.0 <= low.match_score <= 100.0
    assert 0.0 <= high.match_score <= 100.0


def test_match_result_pydantic_validation_and_mocked_agent() -> None:
    """MatchResult validates via Pydantic and evaluate_match preserves deterministic score."""
    resume = _base_resume(skills=["Python", "FastAPI"])
    job = _base_job()

    deterministic = calculate_match_score(resume, job)
    assert isinstance(deterministic, MatchResult)

    mock_client = MagicMock()
    mock_client.models.generate_content.return_value = SimpleNamespace(
        parsed=None,
        text=(
            '{"strengths": ["Strong Python and FastAPI background"], '
            '"reasons": ["Matches core backend stack; missing PostgreSQL and Docker."]}'
        ),
    )

    enriched = evaluate_match(resume, job, client=mock_client, use_llm=True)
    assert isinstance(enriched, MatchResult)
    assert enriched.match_score == deterministic.match_score
    assert enriched.matching_skills == deterministic.matching_skills
    assert enriched.missing_skills == deterministic.missing_skills
    assert enriched.strengths == ["Strong Python and FastAPI background"]
    assert match_scoring_agent.name == "match_scoring_agent"
    assert match_scoring_agent.model == settings.gemini_model
    assert match_scoring_agent.output_schema is MatchResult
