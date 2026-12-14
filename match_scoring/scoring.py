"""Deterministic Python scoring engine for Agent 03 — Match & Scoring (Member 1).

Implements a transparent, weighted 0–100 scoring model comparing a candidate's
`ResumeData` against a `JobData` listing:
    1. Required technical skills: 40%
    2. Experience: 20%
    3. Project relevance: 15%
    4. Education: 10%
    5. Tools and technologies: 15%
"""

from __future__ import annotations

import re
from typing import Iterable

from shared.schemas import JobData, MatchResult, ResumeData

WEIGHT_REQUIRED_SKILLS = 40.0
WEIGHT_EXPERIENCE = 20.0
WEIGHT_PROJECT_RELEVANCE = 15.0
WEIGHT_EDUCATION = 10.0
WEIGHT_TOOLS_TECH = 15.0

SKILL_ALIASES: dict[str, str] = {
    "py": "python",
    "js": "javascript",
    "ts": "typescript",
    "reactjs": "react",
    "react.js": "react",
    "nodejs": "node.js",
    "node": "node.js",
    "nextjs": "next.js",
    "postgres": "postgresql",
    "k8s": "kubernetes",
    "scikit learn": "scikit-learn",
    "sklearn": "scikit-learn",
    "tf": "tensorflow",
    "gcp": "google cloud",
    "google cloud platform": "google cloud",
    "aws": "amazon web services",
}

KNOWN_TECH_TERMS: frozenset[str] = frozenset(
    {
        "python",
        "java",
        "javascript",
        "typescript",
        "go",
        "rust",
        "c++",
        "c#",
        "sql",
        "postgresql",
        "mysql",
        "mongodb",
        "redis",
        "fastapi",
        "django",
        "flask",
        "react",
        "next.js",
        "node.js",
        "docker",
        "kubernetes",
        "git",
        "github",
        "linux",
        "amazon web services",
        "google cloud",
        "azure",
        "terraform",
        "ci/cd",
        "pytest",
        "pandas",
        "numpy",
        "scikit-learn",
        "tensorflow",
        "pytorch",
        "streamlit",
        "pydantic",
        "rest",
        "graphql",
    }
)

EDUCATION_KEYWORDS: tuple[str, ...] = (
    "bachelor",
    "master",
    "phd",
    "doctorate",
    "b.s",
    "b.e",
    "b.tech",
    "m.s",
    "m.tech",
    "degree",
    "computer science",
    "engineering",
)


def normalize_skill(skill: str) -> str:
    """Normalize a skill name for case-insensitive, alias-aware comparison."""
    cleaned = re.sub(r"\s+", " ", skill.strip().lower())
    return SKILL_ALIASES.get(cleaned, cleaned)


def deduplicate_skills(skills: Iterable[str]) -> list[tuple[str, str]]:
    """Return `(normalized, display_name)` pairs deduplicated in first-seen order."""
    seen: set[str] = set()
    result: list[tuple[str, str]] = []
    for raw in skills:
        display = re.sub(r"\s+", " ", raw.strip())
        if not display:
            continue
        norm = normalize_skill(display)
        if norm not in seen:
            seen.add(norm)
            result.append((norm, display))
    return result


def _extract_required_years(text: str | None) -> float | None:
    """Extract minimum required years of experience from a requirement string."""
    if not text:
        return None
    range_match = re.search(r"(\d+(?:\.\d+)?)\s*[-–to]+\s*\d+(?:\.\d+)?\s*\+?\s*years?", text.lower())
    if range_match:
        return float(range_match.group(1))
    single_match = re.search(r"(\d+(?:\.\d+)?)\s*\+?\s*years?", text.lower())
    if single_match:
        return float(single_match.group(1))
    return None


def _score_required_skills(
    candidate_norms: set[str],
    job_skills: list[tuple[str, str]],
) -> tuple[float, list[str], list[str], str]:
    """Score required technical skills (40%)."""
    if not job_skills:
        return (
            WEIGHT_REQUIRED_SKILLS * 0.5,
            [],
            [],
            "Required skills (20.0/40): Job listing did not specify required_skills; neutral score applied.",
        )

    matching = [display for norm, display in job_skills if norm in candidate_norms]
    missing = [display for norm, display in job_skills if norm not in candidate_norms]
    ratio = len(matching) / len(job_skills)
    score = round(ratio * WEIGHT_REQUIRED_SKILLS, 2)
    reason = (
        f"Required skills ({score}/{WEIGHT_REQUIRED_SKILLS}): "
        f"Matched {len(matching)} of {len(job_skills)} required skills."
    )
    return score, matching, missing, reason


def _score_experience(resume: ResumeData, job: JobData) -> tuple[float, str, bool]:
    """Score candidate experience against job requirements (20%)."""
    req_text = job.experience_requirements
    if not req_text or not req_text.strip():
        return (
            WEIGHT_EXPERIENCE * 0.5,
            f"Experience ({WEIGHT_EXPERIENCE * 0.5}/{WEIGHT_EXPERIENCE}): "
            "Job listing did not specify experience requirements; neutral score applied.",
            False,
        )

    req_lower = req_text.lower()
    req_years = _extract_required_years(req_text)

    if req_years is not None:
        if resume.experience_years is not None:
            if req_years == 0:
                score = WEIGHT_EXPERIENCE
            elif resume.experience_years >= req_years:
                score = WEIGHT_EXPERIENCE
            else:
                score = round((resume.experience_years / req_years) * WEIGHT_EXPERIENCE, 2)
            reason = (
                f"Experience ({score}/{WEIGHT_EXPERIENCE}): "
                f"Candidate has {resume.experience_years} years vs {req_years}+ years required."
            )
            return score, reason, resume.experience_years >= req_years

        if resume.work_experience:
            score = round(WEIGHT_EXPERIENCE * 0.5, 2)
            return (
                score,
                f"Experience ({score}/{WEIGHT_EXPERIENCE}): "
                f"Job requires {req_years}+ years; candidate has work history but exact years are unspecified.",
                False,
            )

        return (
            0.0,
            f"Experience (0.0/{WEIGHT_EXPERIENCE}): "
            f"Job requires {req_years}+ years, but no professional experience years were found on resume.",
            False,
        )

    # Keyword-based level matching when numeric years are not provided
    cand_level = (resume.experience_level or "").lower()
    if any(k in req_lower for k in ("entry", "junior", "intern", "fresher")):
        if cand_level in ("entry-level", "junior", "intern") or (
            resume.experience_years is not None and resume.experience_years <= 2
        ):
            return (
                WEIGHT_EXPERIENCE,
                f"Experience ({WEIGHT_EXPERIENCE}/{WEIGHT_EXPERIENCE}): Matches entry/junior level requirement.",
                True,
            )
    if "senior" in req_lower:
        if "senior" in cand_level or (
            resume.experience_years is not None and resume.experience_years >= 5
        ):
            return (
                WEIGHT_EXPERIENCE,
                f"Experience ({WEIGHT_EXPERIENCE}/{WEIGHT_EXPERIENCE}): Matches senior level requirement.",
                True,
            )
        return (
            round(WEIGHT_EXPERIENCE * 0.25, 2),
            f"Experience ({round(WEIGHT_EXPERIENCE * 0.25, 2)}/{WEIGHT_EXPERIENCE}): "
            "Job asks for senior level, which is not confirmed on the resume.",
            False,
        )

    return (
        WEIGHT_EXPERIENCE * 0.5,
        f"Experience ({WEIGHT_EXPERIENCE * 0.5}/{WEIGHT_EXPERIENCE}): "
        "Experience requirement could not be numerically compared; neutral score applied.",
        False,
    )


def _score_projects(
    resume: ResumeData,
    job: JobData,
    job_skill_norms: set[str],
) -> tuple[float, str, bool]:
    """Score project relevance based on technologies and descriptions (15%)."""
    if not resume.projects:
        return (
            0.0,
            f"Project relevance (0.0/{WEIGHT_PROJECT_RELEVANCE}): No projects listed on resume.",
            False,
        )

    job_text = f"{job.title} {job.description}".lower()
    target_terms = set(job_skill_norms)
    for term in KNOWN_TECH_TERMS:
        if re.search(rf"\b{re.escape(term)}\b", job_text):
            target_terms.add(term)

    if not target_terms:
        score = round(WEIGHT_PROJECT_RELEVANCE * 0.5, 2)
        return (
            score,
            f"Project relevance ({score}/{WEIGHT_PROJECT_RELEVANCE}): "
            "Insufficient job technical details to measure project overlap; neutral score applied.",
            False,
        )

    matched_terms: set[str] = set()
    for project in resume.projects:
        proj_norms = {norm for norm, _ in deduplicate_skills(project.technologies)}
        proj_text = f"{project.name} {project.description or ''}".lower()
        for term in target_terms:
            if term in proj_norms or re.search(rf"\b{re.escape(term)}\b", proj_text):
                matched_terms.add(term)

    ratio = min(1.0, len(matched_terms) / len(target_terms))
    score = round(ratio * WEIGHT_PROJECT_RELEVANCE, 2)
    reason = (
        f"Project relevance ({score}/{WEIGHT_PROJECT_RELEVANCE}): "
        f"Projects align with {len(matched_terms)} of {len(target_terms)} job technical terms."
    )
    return score, reason, ratio >= 0.5


def _score_education(resume: ResumeData, job: JobData) -> tuple[float, str, bool]:
    """Score candidate education against job description (10%)."""
    job_text = f"{job.description} {job.experience_requirements or ''}".lower()
    job_mentions_edu = any(kw in job_text for kw in EDUCATION_KEYWORDS)

    if not resume.education:
        if not job_mentions_edu:
            score = round(WEIGHT_EDUCATION * 0.5, 2)
            return (
                score,
                f"Education ({score}/{WEIGHT_EDUCATION}): "
                "Education not listed on resume and not explicitly required by job; neutral score applied.",
                False,
            )
        return (
            0.0,
            f"Education (0.0/{WEIGHT_EDUCATION}): "
            "Job mentions education requirements, but education information is missing on resume.",
            False,
        )

    has_degree_details = any(
        edu.degree or edu.field_of_study for edu in resume.education
    )
    if has_degree_details:
        return (
            WEIGHT_EDUCATION,
            f"Education ({WEIGHT_EDUCATION}/{WEIGHT_EDUCATION}): Candidate lists relevant degree details.",
            True,
        )

    score = round(WEIGHT_EDUCATION * 0.7, 2)
    return (
        score,
        f"Education ({score}/{WEIGHT_EDUCATION}): Candidate lists educational institution without degree details.",
        False,
    )


def _score_tools_and_technologies(
    candidate_norms: set[str],
    job: JobData,
    job_skill_norms: set[str],
) -> tuple[float, str]:
    """Score overlap of tools and technologies mentioned in job description (15%)."""
    job_text = job.description.lower()
    job_tools = set(job_skill_norms)
    for term in KNOWN_TECH_TERMS:
        if re.search(rf"\b{re.escape(term)}\b", job_text):
            job_tools.add(term)

    if not job_tools:
        score = round(WEIGHT_TOOLS_TECH * 0.5, 2)
        return (
            score,
            f"Tools & technologies ({score}/{WEIGHT_TOOLS_TECH}): "
            "No specific tools or technologies identified in job posting; neutral score applied.",
        )

    matched = candidate_norms & job_tools
    ratio = len(matched) / len(job_tools)
    score = round(ratio * WEIGHT_TOOLS_TECH, 2)
    return (
        score,
        f"Tools & technologies ({score}/{WEIGHT_TOOLS_TECH}): "
        f"Matched {len(matched)} of {len(job_tools)} tools/technologies.",
    )


def calculate_match_score(resume: ResumeData, job: JobData) -> MatchResult:
    """Compute a transparent 0–100 match score between a resume and a job.

    Args:
        resume: Structured candidate resume data (`ResumeData`).
        job: Structured job listing data (`JobData`).

    Returns:
        Validated `MatchResult` containing the 0–100 score, matching skills,
        missing skills, candidate strengths, and transparent score reasons.
    """
    candidate_skill_pairs = deduplicate_skills(
        [
            *resume.skills,
            *(tech for project in resume.projects for tech in project.technologies),
        ]
    )
    candidate_norms = {norm for norm, _ in candidate_skill_pairs}

    job_skill_pairs = deduplicate_skills(job.required_skills)
    job_skill_norms = {norm for norm, _ in job_skill_pairs}

    skills_score, matching_skills, missing_skills, skills_reason = _score_required_skills(
        candidate_norms, job_skill_pairs
    )
    exp_score, exp_reason, exp_strong = _score_experience(resume, job)
    proj_score, proj_reason, proj_strong = _score_projects(resume, job, job_skill_norms)
    edu_score, edu_reason, edu_strong = _score_education(resume, job)
    tools_score, tools_reason = _score_tools_and_technologies(
        candidate_norms, job, job_skill_norms
    )

    total_score = round(
        skills_score + exp_score + proj_score + edu_score + tools_score, 2
    )
    total_score = max(0.0, min(100.0, total_score))

    strengths: list[str] = []
    if matching_skills:
        strengths.append(f"Matching skills: {', '.join(matching_skills)}")
    if exp_strong:
        strengths.append("Meets or exceeds stated experience requirements.")
    if proj_strong:
        strengths.append("Projects demonstrate relevant hands-on technologies.")
    if edu_strong:
        strengths.append("Educational background supports the role.")

    reasons = [
        skills_reason,
        exp_reason,
        proj_reason,
        edu_reason,
        tools_reason,
    ]

    return MatchResult(
        job_id=job.job_id,
        match_score=total_score,
        matching_skills=matching_skills,
        missing_skills=missing_skills,
        strengths=strengths,
        reasons=reasons,
    )
