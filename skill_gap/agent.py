"""Skill Gap & Roadmap Agent (Agent 04) — Member 2.

Defines the Google ADK `skill_gap_agent` and `analyze_skill_gap` helper to
identify missing required skills and generate a personalized, realistic
learning roadmap in `SkillGapResult` format.
"""

from __future__ import annotations

import json
from typing import Optional

from google import genai
from google.adk.agents import LlmAgent
from google.genai import types
from pydantic import BaseModel, Field

from shared.config import settings
from shared.schemas import JobData, ResumeData, RoadmapStep, SkillGapResult
from skill_gap.roadmap import build_skill_gap_result


class _RoadmapRefinement(BaseModel):
    """Structured LLM refinement for recommendations and roadmap steps."""

    recommendations: list[str] = Field(default_factory=list)
    roadmap: list[RoadmapStep] = Field(default_factory=list)


SKILL_GAP_INSTRUCTION = """
You are the Skill Gap & Roadmap Agent (Agent 04) in a multi-agent job hunting system.

Your task is to compare a candidate's `ResumeData` against a selected `JobData`
and produce a practical, realistic `SkillGapResult`.

Workflow:
1. ALWAYS call `build_skill_gap_result(resume=..., job=...)` first to compute
   the prioritized `missing_skills`, baseline `recommendations`, verified
   `learning_resources`, and structured `roadmap`.
2. NEVER invent candidate qualifications, courses, certificates, or unverified URLs.
3. Describe skills absent from the resume as unlisted or unverified rather than
   claiming the candidate definitely lacks them.
4. Keep `job_id`, `missing_skills`, and `learning_resources` grounded in the tool output.
5. Return a valid `SkillGapResult` JSON object.
""".strip()


skill_gap_agent = LlmAgent(
    name="skill_gap_agent",
    model=settings.gemini_model,
    description=(
        "Analyzes missing skills between ResumeData and JobData and generates "
        "a prioritized, personalized learning roadmap in SkillGapResult format."
    ),
    instruction=SKILL_GAP_INSTRUCTION,
    tools=[build_skill_gap_result],
    output_schema=SkillGapResult,
    output_key="skill_gap_result",
    generate_content_config=types.GenerateContentConfig(temperature=0.0),
)


def analyze_skill_gap(
    resume: ResumeData,
    job: JobData,
    client: Optional[genai.Client] = None,
    use_llm: bool = False,
) -> SkillGapResult:
    """Analyze skill gaps and build a personalized learning roadmap.

    Deterministic skill comparison, prioritization, and verified official resource
    mapping are always computed by `build_skill_gap_result(resume, job)`. When
    `use_llm=True`, Gemini refines the recommendations and roadmap phrasing
    without altering `job_id`, `missing_skills`, or `learning_resources`.

    Args:
        resume: Structured candidate resume data.
        job: Selected job listing data.
        client: Optional pre-configured `google.genai.Client` (useful for testing).
        use_llm: Whether to refine recommendations/roadmap text via Gemini.

    Returns:
        Validated `SkillGapResult` instance.
    """
    base_result = build_skill_gap_result(resume, job)
    if not use_llm or not base_result.missing_skills:
        return base_result

    if client is None:
        if not settings.google_api_key:
            raise ValueError(
                "GOOGLE_API_KEY is not set. Please configure it in your .env file."
            )
        client = genai.Client(api_key=settings.google_api_key)

    prompt = (
        "Refine the recommendations and roadmap steps for this SkillGapResult.\n"
        "Do NOT invent candidate skills, URLs, or guaranteed outcomes.\n\n"
        f"Base SkillGapResult:\n{base_result.model_dump_json(indent=2)}\n\n"
        f"ResumeData:\n{resume.model_dump_json(indent=2)}\n\n"
        f"JobData:\n{job.model_dump_json(indent=2)}"
    )

    response = client.models.generate_content(
        model=settings.gemini_model,
        contents=prompt,
        config=types.GenerateContentConfig(
            temperature=0.0,
            response_mime_type="application/json",
            response_schema=_RoadmapRefinement,
        ),
    )

    refinement: _RoadmapRefinement | None = None
    if getattr(response, "parsed", None) is not None and isinstance(
        response.parsed, _RoadmapRefinement
    ):
        refinement = response.parsed
    elif getattr(response, "text", None):
        refinement = _RoadmapRefinement.model_validate(json.loads(response.text))

    if refinement is None:
        return base_result

    return SkillGapResult(
        job_id=base_result.job_id,
        missing_skills=base_result.missing_skills,
        recommendations=refinement.recommendations or base_result.recommendations,
        learning_resources=base_result.learning_resources,
        roadmap=refinement.roadmap or base_result.roadmap,
    )
