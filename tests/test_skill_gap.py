"""Unit tests for Agent 04 — Skill Gap & Roadmap Agent (Member 2)."""

from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

from shared.config import settings
from shared.schemas import (
    JobData,
    LearningResource,
    ProjectEntry,
    ResumeData,
    RoadmapStep,
    SkillGapResult,
)
from skill_gap.agent import analyze_skill_gap, skill_gap_agent
from skill_gap.roadmap import build_skill_gap_result, categorize_skill


def _base_resume(**overrides: object) -> ResumeData:
    """Create a baseline ResumeData fixture."""
    defaults: dict[str, object] = {
        "name": "Priya Nair",
        "skills": ["Python", "SQL"],
        "projects": [
            ProjectEntry(
                name="CLI Tracker",
                description="Built a Python CLI tool with SQLite.",
                technologies=["Python"],
            )
        ],
        "experience_level": "Entry-Level",
        "experience_years": 1.0,
    }
    defaults.update(overrides)
    return ResumeData(**defaults)


def _base_job(**overrides: object) -> JobData:
    """Create a baseline JobData fixture."""
    defaults: dict[str, object] = {
        "job_id": "job-404",
        "title": "FastAPI Backend Engineer",
        "company": "CloudScale",
        "location": "Remote",
        "description": (
            "Build FastAPI microservices backed by PostgreSQL and Docker. "
            "FastAPI experience is essential."
        ),
        "required_skills": ["Python", "FastAPI", "PostgreSQL", "Docker"],
        "experience_requirements": "1-2 years",
    }
    defaults.update(overrides)
    return JobData(**defaults)


def test_multiple_missing_skills() -> None:
    """Identifies all missing required skills and creates roadmap steps for each."""
    result = analyze_skill_gap(_base_resume(), _base_job())
    assert set(result.missing_skills) == {"FastAPI", "PostgreSQL", "Docker"}
    assert len(result.roadmap) == 3
    assert len(result.learning_resources) == 3


def test_no_missing_skills() -> None:
    """When candidate covers all required skills, missing_skills and roadmap are empty."""
    full_resume = _base_resume(skills=["Python", "FastAPI", "PostgreSQL", "Docker"])
    result = analyze_skill_gap(full_resume, _base_job())
    assert result.missing_skills == []
    assert result.roadmap == []
    assert result.learning_resources == []
    assert any("all listed required_skills" in r.lower() for r in result.recommendations)


def test_empty_resume_skills() -> None:
    """Empty resume skills treats required skills as unlisted/unverified without error."""
    empty_resume = ResumeData(skills=[], projects=[])
    result = analyze_skill_gap(empty_resume, _base_job())
    assert set(result.missing_skills) == {"Python", "FastAPI", "PostgreSQL", "Docker"}
    assert any("unlisted/unverified" in r.lower() for r in result.recommendations)


def test_empty_job_requirements() -> None:
    """Empty job required_skills returns empty gaps and explains why."""
    sparse_job = _base_job(required_skills=[])
    result = analyze_skill_gap(_base_resume(), sparse_job)
    assert result.missing_skills == []
    assert result.roadmap == []
    assert any("did not specify structured required_skills" in r for r in result.recommendations)


def test_duplicate_skills_deduplicated() -> None:
    """Duplicate skills in resume or job posting are deduplicated."""
    job = _base_job(required_skills=["FastAPI", "fastapi", "FASTAPI", "Docker", "docker"])
    result = analyze_skill_gap(_base_resume(), job)
    assert result.missing_skills == ["FastAPI", "Docker"]


def test_case_insensitive_skill_matching() -> None:
    """Case differences and common aliases match without false skill gaps."""
    resume = _base_resume(skills=["python", "postgres", "DOCKER"])
    job = _base_job(required_skills=["PYTHON", "PostgreSQL", "docker"])
    result = analyze_skill_gap(resume, job)
    assert result.missing_skills == []


def test_missing_optional_information() -> None:
    """Missing job description and candidate experience fields are handled gracefully."""
    sparse_resume = ResumeData(skills=["Python"])
    sparse_job = JobData(
        job_id="job-sparse",
        title="Backend Developer",
        company="Startup",
        description="",
        required_skills=["Python", "Docker"],
        experience_requirements=None,
    )
    result = analyze_skill_gap(sparse_resume, sparse_job)
    assert result.job_id == "job-sparse"
    assert result.missing_skills == ["Docker"]
    assert len(result.roadmap) == 1
    assert any("not specified on resume" in item.lower() for item in result.roadmap[0].action_items)


def test_roadmap_generation_contents() -> None:
    """Each roadmap step includes duration, category, topics, and mini-project."""
    result = analyze_skill_gap(_base_resume(), _base_job())
    for step in result.roadmap:
        assert isinstance(step, RoadmapStep)
        assert step.phase.startswith("Step ")
        assert len(step.focus_skills) == 1
        assert len(step.action_items) >= 3
        assert step.suggested_project is not None and len(step.suggested_project) > 0


def test_skill_priority_and_categorization() -> None:
    """Skills in title/description rank ahead of less prominent skills."""
    job = _base_job(
        title="Docker Infrastructure Engineer",
        description="Docker is used daily for containerization. Docker pipelines required.",
        required_skills=["Git", "PostgreSQL", "Docker"],
    )
    result = analyze_skill_gap(ResumeData(skills=[]), job)
    assert result.missing_skills[0] == "Docker"
    assert categorize_skill("Python") == "Programming Languages"
    assert categorize_skill("PostgreSQL") == "Databases"
    assert categorize_skill("Docker") == "DevOps & Infrastructure"


def test_pydantic_output_validation_and_mocked_llm() -> None:
    """SkillGapResult validates via Pydantic and mocked Gemini preserves deterministic fields."""
    mock_client = MagicMock()
    mock_client.models.generate_content.return_value = SimpleNamespace(
        parsed=None,
        text=(
            '{"recommendations": ["Prioritize FastAPI first, then PostgreSQL and Docker."], '
            '"roadmap": [{"phase": "Step 1 (2-3 weeks)", "focus_skills": ["FastAPI"], '
            '"action_items": ["Learn routing and Pydantic models"], '
            '"suggested_project": "Build a small REST API"}]}'
        ),
    )

    result = analyze_skill_gap(_base_resume(), _base_job(), client=mock_client, use_llm=True)
    assert isinstance(result, SkillGapResult)
    assert result.job_id == "job-404"
    assert set(result.missing_skills) == {"FastAPI", "PostgreSQL", "Docker"}
    assert all(isinstance(r, LearningResource) for r in result.learning_resources)
    assert result.recommendations == ["Prioritize FastAPI first, then PostgreSQL and Docker."]
    assert skill_gap_agent.name == "skill_gap_agent"
    assert skill_gap_agent.model == settings.gemini_model
    assert skill_gap_agent.output_schema is SkillGapResult
    assert skill_gap_agent.output_key == "skill_gap_result"
    assert build_skill_gap_result in skill_gap_agent.tools


def test_no_fabricated_candidate_skills_or_urls() -> None:
    """Unknown skills do not fabricate URLs, and resume is never mutated."""
    resume = _base_resume(skills=["Python"])
    job = _base_job(required_skills=["Python", "ProprietaryToolXYZ"])
    result = analyze_skill_gap(resume, job)

    assert resume.skills == ["Python"]
    assert result.missing_skills == ["ProprietaryToolXYZ"]
    assert len(result.learning_resources) == 1
    assert result.learning_resources[0].skill == "ProprietaryToolXYZ"
    assert result.learning_resources[0].url is None


def test_correct_job_id_and_invalid_input_handling() -> None:
    """Result preserves exact job_id and invalid inputs raise TypeError/ValueError."""
    result = analyze_skill_gap(_base_resume(), _base_job(job_id="custom-id-99"))
    assert result.job_id == "custom-id-99"

    with pytest.raises(TypeError):
        build_skill_gap_result("not-a-resume", _base_job())  # type: ignore[arg-type]

    with pytest.raises(ValueError, match="job.job_id"):
        build_skill_gap_result(_base_resume(), _base_job(job_id="  "))
