"""Full system pipeline orchestration for the Job Hunting Multi-Agent AI System.

Connects all four specialized agents in sequence:
    1. resume_parser_agent (Agent 01)
    2. job_finder_agent (Agent 02)
    3. match_scoring_agent (Agent 03)
    4. skill_gap_agent (Agent 04)

Provides both:
- `root_agent`: Google ADK `SequentialAgent` for ADK runner compatibility.
- `run_job_hunting_pipeline`: Primary Python orchestration function handling
  multi-job scoring loops, ranking, per-job error isolation, and skill-gap
  generation for top matches.
"""

from __future__ import annotations

from typing import Optional

from google import genai
from google.adk.agents import SequentialAgent
from pydantic import BaseModel, Field

from job_finder.agent import find_jobs, job_finder_agent
from match_scoring.agent import evaluate_match, match_scoring_agent
from resume_parser.agent import parse_resume_file, resume_parser_agent
from shared.schemas import JobData, MatchResult, ResumeData, SkillGapResult
from skill_gap.agent import analyze_skill_gap, skill_gap_agent

root_agent = SequentialAgent(
    name="job_hunting_pipeline",
    description=(
        "Sequential multi-agent workflow executing Resume Parser, Job Finder, "
        "Match & Scoring, and Skill Gap & Roadmap agents."
    ),
    sub_agents=[
        resume_parser_agent,
        job_finder_agent,
        match_scoring_agent,
        skill_gap_agent,
    ],
)


class RankedJobItem(BaseModel):
    """A single job paired with its match score and optional skill-gap analysis."""

    job: JobData
    match_result: MatchResult
    skill_gap: Optional[SkillGapResult] = None


class PipelineResult(BaseModel):
    """Structured output returned by `run_job_hunting_pipeline`."""

    resume_data: ResumeData
    jobs: list[JobData] = Field(default_factory=list)
    match_results: list[MatchResult] = Field(default_factory=list)
    ranked_jobs: list[RankedJobItem] = Field(default_factory=list)
    skill_gap_results: dict[str, SkillGapResult] = Field(default_factory=dict)
    errors: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)


def run_job_hunting_pipeline(
    file_path: str,
    preferred_role: str,
    preferred_location: str = "",
    top_n: int = 10,
    use_llm: bool = True,
    top_skill_gap_count: int = 3,
    gemini_client: Optional[genai.Client] = None,
    jsearch_api_key: Optional[str] = None,
) -> PipelineResult:
    """Execute the end-to-end 4-agent job hunting workflow.

    Args:
        file_path: Path to the uploaded `.pdf` or `.docx` resume.
        preferred_role: Target job title or role.
        preferred_location: Preferred job location (optional).
        top_n: Maximum number of job listings to retrieve.
        use_llm: Whether Agents 03 and 04 may use Gemini for explanation/refinement.
        top_skill_gap_count: Number of top-ranked jobs to generate roadmaps for.
        gemini_client: Optional pre-configured `google.genai.Client` (for testing).
        jsearch_api_key: Optional JSearch API key override (for testing).

    Returns:
        `PipelineResult` containing parsed resume, retrieved jobs, match results,
        ranked jobs sorted by `match_score` descending, skill-gap roadmaps, and
        any non-fatal errors/warnings.

    Raises:
        ValueError: If `preferred_role` is empty, `top_n < 1`, or critical inputs
            (invalid resume, missing API keys) fail.
        FileNotFoundError: If `file_path` does not exist.
    """
    clean_role = (preferred_role or "").strip()
    if not clean_role:
        raise ValueError("Preferred job role cannot be empty.")
    if top_n < 1:
        raise ValueError("top_n must be at least 1.")

    # Step 1: Parse Resume (Agent 01)
    resume_data = parse_resume_file(file_path, client=gemini_client)

    # Step 2: Search Live Jobs (Agent 02)
    jobs = find_jobs(
        role=clean_role,
        location=preferred_location,
        skills=resume_data.skills or None,
        num_results=top_n,
        api_key=jsearch_api_key,
    )

    errors: list[str] = []
    warnings: list[str] = []

    if not jobs:
        warnings.append(
            f"No job listings found for '{clean_role}'"
            + (f" in '{preferred_location}'." if preferred_location.strip() else ".")
        )
        return PipelineResult(
            resume_data=resume_data,
            jobs=[],
            match_results=[],
            ranked_jobs=[],
            skill_gap_results={},
            errors=errors,
            warnings=warnings,
        )

    # Step 3: Score Each Job (Agent 03) with per-job error isolation
    scored_pairs: list[tuple[JobData, MatchResult]] = []
    for job in jobs:
        try:
            match_result = evaluate_match(
                resume_data,
                job,
                client=gemini_client,
                use_llm=use_llm,
            )
            scored_pairs.append((job, match_result))
        except Exception as exc:  # noqa: BLE001 — isolate individual job failure
            errors.append(
                f"Scoring failed for '{job.title}' at '{job.company}' (job_id={job.job_id}): {exc}"
            )

    # Step 4: Rank Jobs by match_score descending
    scored_pairs.sort(key=lambda pair: pair[1].match_score, reverse=True)
    match_results = [pair[1] for pair in scored_pairs]

    # Step 5: Generate Skill Gap & Roadmaps for Top Matches (Agent 04)
    skill_gap_results: dict[str, SkillGapResult] = {}
    limit = max(0, top_skill_gap_count)
    for job, _ in scored_pairs[:limit]:
        try:
            gap_result = analyze_skill_gap(
                resume_data,
                job,
                client=gemini_client,
                use_llm=use_llm,
            )
            skill_gap_results[job.job_id] = gap_result
        except Exception as exc:  # noqa: BLE001 — isolate individual roadmap failure
            errors.append(
                f"Skill-gap analysis failed for '{job.title}' (job_id={job.job_id}): {exc}"
            )

    ranked_jobs = [
        RankedJobItem(
            job=job,
            match_result=match_result,
            skill_gap=skill_gap_results.get(job.job_id),
        )
        for job, match_result in scored_pairs
    ]

    return PipelineResult(
        resume_data=resume_data,
        jobs=jobs,
        match_results=match_results,
        ranked_jobs=ranked_jobs,
        skill_gap_results=skill_gap_results,
        errors=errors,
        warnings=warnings,
    )
