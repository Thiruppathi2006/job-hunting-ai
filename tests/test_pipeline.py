"""Integration tests for the full 4-agent pipeline (`pipeline/agent.py`)."""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest
from docx import Document

from pipeline.agent import PipelineResult, RankedJobItem, root_agent, run_job_hunting_pipeline
from shared.schemas import JobData, MatchResult, ResumeData, SkillGapResult


def _create_docx_resume(path: Path) -> Path:
    """Create a temporary valid DOCX resume file."""
    doc = Document()
    doc.add_paragraph("Alex Rivera")
    doc.add_paragraph("Skills: Python, FastAPI, SQL")
    doc.add_paragraph("B.S. in Computer Science")
    doc.save(str(path))
    return path


def _sample_resume() -> ResumeData:
    """Return a structured ResumeData fixture."""
    return ResumeData(
        name="Alex Rivera",
        skills=["Python", "FastAPI", "SQL"],
        experience_level="Mid-Level",
        experience_years=3.0,
    )


def _sample_jobs() -> list[JobData]:
    """Return multiple JobData fixtures with different skill overlaps."""
    return [
        JobData(
            job_id="job-low",
            title="Rust Systems Engineer",
            company="SystemsCo",
            location="Remote",
            description="Build systems in Rust and Kubernetes.",
            required_skills=["Rust", "Kubernetes", "Docker"],
            experience_requirements="5+ years",
        ),
        JobData(
            job_id="job-high",
            title="FastAPI Python Developer",
            company="CloudScale",
            location="Bengaluru",
            description="Build FastAPI services with Python and SQL.",
            required_skills=["Python", "FastAPI", "SQL"],
            experience_requirements="2+ years",
            apply_url="https://example.com/jobs/high",
        ),
        JobData(
            job_id="job-mid",
            title="Backend Engineer",
            company="DataFlow",
            location="Remote",
            description="Build Python APIs with PostgreSQL and Docker.",
            required_skills=["Python", "PostgreSQL", "Docker"],
            experience_requirements="2+ years",
        ),
    ]


def _mock_gemini_client_for_resume(resume: ResumeData) -> MagicMock:
    """Create a mocked google.genai.Client returning `resume` JSON."""
    client = MagicMock()
    client.models.generate_content.return_value = SimpleNamespace(
        parsed=None,
        text=resume.model_dump_json(),
    )
    return client


@patch("pipeline.agent.find_jobs")
def test_end_to_end_pipeline_ranking_and_skill_gaps(
    mock_find_jobs: MagicMock,
    tmp_path: Path,
) -> None:
    """Parses resume, searches jobs, scores multiple jobs, ranks descending, and builds skill gaps."""
    resume_path = _create_docx_resume(tmp_path / "resume.docx")
    resume = _sample_resume()
    jobs = _sample_jobs()
    mock_find_jobs.return_value = jobs
    mock_client = _mock_gemini_client_for_resume(resume)

    result = run_job_hunting_pipeline(
        file_path=str(resume_path),
        preferred_role="Python Backend Developer",
        preferred_location="Remote",
        top_n=5,
        use_llm=False,
        top_skill_gap_count=2,
        gemini_client=mock_client,
        jsearch_api_key="test-jsearch-key",
    )

    assert isinstance(result, PipelineResult)
    assert result.resume_data.name == "Alex Rivera"
    assert len(result.jobs) == 3
    assert len(result.match_results) == 3
    assert len(result.ranked_jobs) == 3
    assert result.errors == []
    assert result.warnings == []

    # Verify descending ranking
    scores = [item.match_result.match_score for item in result.ranked_jobs]
    assert scores == sorted(scores, reverse=True)
    assert result.ranked_jobs[0].job.job_id == "job-high"
    assert result.ranked_jobs[-1].job.job_id == "job-low"

    # Verify skill gaps generated only for top_skill_gap_count=2
    assert len(result.skill_gap_results) == 2
    assert result.ranked_jobs[0].skill_gap is not None
    assert result.ranked_jobs[1].skill_gap is not None
    assert result.ranked_jobs[2].skill_gap is None
    assert isinstance(result.ranked_jobs[0], RankedJobItem)
    assert isinstance(result.ranked_jobs[0].match_result, MatchResult)
    assert isinstance(result.ranked_jobs[0].skill_gap, SkillGapResult)

    # Verify Agent 02 received candidate skills
    mock_find_jobs.assert_called_once_with(
        role="Python Backend Developer",
        location="Remote",
        skills=["Python", "FastAPI", "SQL"],
        num_results=5,
        api_key="test-jsearch-key",
    )

    # use_llm=False: Gemini should only be called once (for resume parsing), not for Agents 03/04
    assert mock_client.models.generate_content.call_count == 1


@patch("pipeline.agent.find_jobs")
def test_pipeline_handles_empty_job_results(
    mock_find_jobs: MagicMock,
    tmp_path: Path,
) -> None:
    """Zero job results returns a structured warning without scoring or skill-gap errors."""
    resume_path = _create_docx_resume(tmp_path / "resume.docx")
    mock_find_jobs.return_value = []
    mock_client = _mock_gemini_client_for_resume(_sample_resume())

    result = run_job_hunting_pipeline(
        file_path=str(resume_path),
        preferred_role="Rare Niche Role",
        preferred_location="Nowhere",
        use_llm=False,
        gemini_client=mock_client,
        jsearch_api_key="test-jsearch-key",
    )

    assert result.jobs == []
    assert result.match_results == []
    assert result.ranked_jobs == []
    assert result.skill_gap_results == {}
    assert len(result.warnings) == 1
    assert "No job listings found" in result.warnings[0]


@patch("pipeline.agent.evaluate_match")
@patch("pipeline.agent.find_jobs")
def test_pipeline_isolates_individual_scoring_failure(
    mock_find_jobs: MagicMock,
    mock_evaluate_match: MagicMock,
    tmp_path: Path,
) -> None:
    """One failed job evaluation records an error without losing the remaining jobs."""
    resume_path = _create_docx_resume(tmp_path / "resume.docx")
    jobs = _sample_jobs()[:2]
    mock_find_jobs.return_value = jobs
    mock_client = _mock_gemini_client_for_resume(_sample_resume())

    def _side_effect(resume: ResumeData, job: JobData, **kwargs: object) -> MatchResult:
        if job.job_id == "job-low":
            raise RuntimeError("Simulated scoring error")
        return MatchResult(job_id=job.job_id, match_score=95.0)

    mock_evaluate_match.side_effect = _side_effect

    result = run_job_hunting_pipeline(
        file_path=str(resume_path),
        preferred_role="Python Developer",
        use_llm=False,
        gemini_client=mock_client,
        jsearch_api_key="test-jsearch-key",
    )

    assert len(result.ranked_jobs) == 1
    assert result.ranked_jobs[0].job.job_id == "job-high"
    assert len(result.errors) == 1
    assert "job-low" in result.errors[0]


def test_pipeline_invalid_resume_and_empty_role(tmp_path: Path) -> None:
    """Invalid/missing resume and empty role raise explicit errors."""
    with pytest.raises(ValueError, match="Preferred job role"):
        run_job_hunting_pipeline(
            file_path=str(tmp_path / "missing.pdf"),
            preferred_role="   ",
        )

    with pytest.raises(FileNotFoundError, match="Resume file not found"):
        run_job_hunting_pipeline(
            file_path=str(tmp_path / "missing.pdf"),
            preferred_role="Python Developer",
        )


def test_pipeline_missing_api_credentials(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Missing GOOGLE_API_KEY or JSEARCH_API_KEY raises explicit ValueError."""
    from shared.config import Settings

    resume_path = _create_docx_resume(tmp_path / "resume.docx")
    monkeypatch.setattr(
        "resume_parser.agent.settings",
        Settings(google_api_key="", jsearch_api_key=""),
    )

    with pytest.raises(ValueError, match="GOOGLE_API_KEY"):
        run_job_hunting_pipeline(
            file_path=str(resume_path),
            preferred_role="Python Developer",
        )

    mock_client = _mock_gemini_client_for_resume(_sample_resume())
    with pytest.raises(ValueError, match="JSEARCH_API_KEY"):
        run_job_hunting_pipeline(
            file_path=str(resume_path),
            preferred_role="Python Developer",
            gemini_client=mock_client,
            jsearch_api_key="",
        )


def test_adk_root_agent_sequential_configuration() -> None:
    """Verify ADK root_agent wires all four agents in the required sequence."""
    assert root_agent.name == "job_hunting_pipeline"
    sub_names = [agent.name for agent in root_agent.sub_agents]
    assert sub_names == [
        "resume_parser_agent",
        "job_finder_agent",
        "match_scoring_agent",
        "skill_gap_agent",
    ]
