"""Skill gap analysis and personalized learning roadmap engine — Agent 04 (Member 2).

Compares a candidate's `ResumeData` against a selected `JobData` to identify
unlisted/missing required skills, categorize and prioritize them, and build a
practical, realistic learning roadmap with verified official documentation or
unlinked resource names (never fabricating URLs or candidate qualifications).
"""

from __future__ import annotations

import re
from typing import Iterable, Optional

from shared.schemas import (
    JobData,
    LearningResource,
    MatchResult,
    ResumeData,
    RoadmapStep,
    SkillGapResult,
)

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

SKILL_CATEGORIES: dict[str, str] = {
    "python": "Programming Languages",
    "java": "Programming Languages",
    "javascript": "Programming Languages",
    "typescript": "Programming Languages",
    "go": "Programming Languages",
    "rust": "Programming Languages",
    "c++": "Programming Languages",
    "c#": "Programming Languages",
    "sql": "Programming Languages",
    "fastapi": "Frameworks & Libraries",
    "django": "Frameworks & Libraries",
    "flask": "Frameworks & Libraries",
    "react": "Frameworks & Libraries",
    "next.js": "Frameworks & Libraries",
    "node.js": "Frameworks & Libraries",
    "pandas": "Frameworks & Libraries",
    "numpy": "Frameworks & Libraries",
    "scikit-learn": "Frameworks & Libraries",
    "tensorflow": "Frameworks & Libraries",
    "pytorch": "Frameworks & Libraries",
    "streamlit": "Frameworks & Libraries",
    "pydantic": "Frameworks & Libraries",
    "pytest": "Frameworks & Libraries",
    "postgresql": "Databases",
    "mysql": "Databases",
    "mongodb": "Databases",
    "redis": "Databases",
    "amazon web services": "Cloud",
    "google cloud": "Cloud",
    "azure": "Cloud",
    "docker": "DevOps & Infrastructure",
    "kubernetes": "DevOps & Infrastructure",
    "terraform": "DevOps & Infrastructure",
    "ci/cd": "DevOps & Infrastructure",
    "linux": "DevOps & Infrastructure",
    "git": "Tools & Other Technical Skills",
    "github": "Tools & Other Technical Skills",
    "rest": "Tools & Other Technical Skills",
    "graphql": "Tools & Other Technical Skills",
}

CATEGORY_PRIORITY: dict[str, int] = {
    "Programming Languages": 1,
    "Frameworks & Libraries": 2,
    "Databases": 3,
    "Cloud": 4,
    "DevOps & Infrastructure": 5,
    "Tools & Other Technical Skills": 6,
}

# Verified official documentation URLs only; unknown skills fall back to url=None.
OFFICIAL_RESOURCES: dict[str, tuple[str, str]] = {
    "python": ("Official Python Documentation", "https://docs.python.org/3/"),
    "javascript": ("MDN Web Docs — JavaScript", "https://developer.mozilla.org/en-US/docs/Web/JavaScript"),
    "typescript": ("TypeScript Official Handbook", "https://www.typescriptlang.org/docs/"),
    "fastapi": ("FastAPI Official Documentation", "https://fastapi.tiangolo.com/"),
    "django": ("Django Official Documentation", "https://docs.djangoproject.com/"),
    "flask": ("Flask Official Documentation", "https://flask.palletsprojects.com/"),
    "react": ("React Official Documentation", "https://react.dev/learn"),
    "next.js": ("Next.js Official Documentation", "https://nextjs.org/docs"),
    "node.js": ("Node.js Official Documentation", "https://nodejs.org/en/docs"),
    "postgresql": ("PostgreSQL Official Documentation", "https://www.postgresql.org/docs/"),
    "mongodb": ("MongoDB Official Manual", "https://www.mongodb.com/docs/manual/"),
    "redis": ("Redis Official Documentation", "https://redis.io/docs/"),
    "docker": ("Docker Official Get Started Guide", "https://docs.docker.com/get-started/"),
    "kubernetes": ("Kubernetes Official Documentation", "https://kubernetes.io/docs/home/"),
    "terraform": ("Terraform Official Documentation", "https://developer.hashicorp.com/terraform/docs"),
    "amazon web services": ("AWS Official Documentation", "https://docs.aws.amazon.com/"),
    "google cloud": ("Google Cloud Official Documentation", "https://cloud.google.com/docs"),
    "azure": ("Microsoft Azure Documentation", "https://learn.microsoft.com/en-us/azure/"),
    "pytest": ("pytest Official Documentation", "https://docs.pytest.org/"),
    "pydantic": ("Pydantic Official Documentation", "https://docs.pydantic.dev/latest/"),
    "streamlit": ("Streamlit Official Documentation", "https://docs.streamlit.io/"),
    "git": ("Pro Git Official Book", "https://git-scm.com/book/en/v2"),
}

DEFAULT_TOPICS_BY_CATEGORY: dict[str, list[str]] = {
    "Programming Languages": [
        "Core syntax, data structures, and error handling",
        "Idiomatic patterns, modules, and unit testing",
    ],
    "Frameworks & Libraries": [
        "Core architecture, routing/components, and configuration",
        "Input validation, testing, and error handling",
    ],
    "Databases": [
        "Schema design, indexing, and CRUD queries",
        "Transactions, connection pooling, and migrations",
    ],
    "Cloud": [
        "Core compute, storage, and IAM permissions",
        "Deploying and monitoring a small service",
    ],
    "DevOps & Infrastructure": [
        "Core CLI workflow, configuration files, and local setup",
        "Automation, reproducibility, and troubleshooting",
    ],
    "Tools & Other Technical Skills": [
        "Core concepts and standard workflow",
        "Integrating the tool into a small end-to-end project",
    ],
}

ESTIMATED_DURATION_BY_CATEGORY: dict[str, str] = {
    "Programming Languages": "3–4 weeks (part-time)",
    "Frameworks & Libraries": "2–3 weeks (part-time)",
    "Databases": "2 weeks (part-time)",
    "Cloud": "2–3 weeks (part-time)",
    "DevOps & Infrastructure": "1–2 weeks (part-time)",
    "Tools & Other Technical Skills": "1 week (part-time)",
}


def normalize_skill(skill: str) -> str:
    """Normalize a skill name for case-insensitive, alias-aware matching."""
    cleaned = re.sub(r"\s+", " ", skill.strip().lower())
    return SKILL_ALIASES.get(cleaned, cleaned)


def deduplicate_skills(skills: Iterable[str]) -> list[tuple[str, str]]:
    """Return `(normalized, display_name)` pairs deduplicated in first-seen order."""
    seen: set[str] = set()
    result: list[tuple[str, str]] = []
    for raw in skills:
        if not isinstance(raw, str):
            continue
        display = re.sub(r"\s+", " ", raw.strip())
        if not display:
            continue
        norm = normalize_skill(display)
        if norm not in seen:
            seen.add(norm)
            result.append((norm, display))
    return result


def categorize_skill(skill: str) -> str:
    """Categorize a skill into a standard technical domain."""
    return SKILL_CATEGORIES.get(normalize_skill(skill), "Tools & Other Technical Skills")


def identify_missing_skills(resume: ResumeData, job: JobData) -> list[str]:
    """Identify required job skills that are unlisted on the candidate's resume."""
    candidate_pairs = deduplicate_skills(
        [
            *resume.skills,
            *(tech for project in resume.projects for tech in project.technologies),
        ]
    )
    candidate_norms = {norm for norm, _ in candidate_pairs}
    job_pairs = deduplicate_skills(job.required_skills)
    return [display for norm, display in job_pairs if norm not in candidate_norms]


def prioritize_missing_skills(missing_skills: list[str], job: JobData) -> list[str]:
    """Prioritize missing skills by prominence in the job posting and category."""
    title_text = (job.title or "").lower()
    desc_text = (job.description or "").lower()

    def _sort_key(skill: str) -> tuple[int, int, int, str]:
        norm = normalize_skill(skill)
        in_title = 0 if re.search(rf"\b{re.escape(norm)}\b", title_text) else 1
        mentions = len(re.findall(rf"\b{re.escape(norm)}\b", desc_text))
        cat_rank = CATEGORY_PRIORITY.get(categorize_skill(skill), 99)
        return (in_title, -mentions, cat_rank, norm)

    return sorted(missing_skills, key=_sort_key)


def _extract_why_required(skill: str, job: JobData) -> str:
    """Extract a grounded reason why the job requires `skill` from `job.description`."""
    desc = (job.description or "").strip()
    if not desc:
        return "Listed in job required_skills (detailed job description not provided)."

    norm = normalize_skill(skill)
    for sentence in re.split(r"(?<=[.!?])\s+", desc):
        if re.search(rf"\b{re.escape(norm)}\b", sentence, flags=re.IGNORECASE) or (
            skill.lower() in sentence.lower()
        ):
            snippet = sentence.strip()
            return snippet if len(snippet) <= 180 else f"{snippet[:177]}..."

    return f"Listed in required_skills for {job.title}."


def _candidate_level_note(resume: ResumeData) -> str:
    """Summarize candidate's stated experience level without inventing details."""
    parts: list[str] = []
    if resume.experience_level:
        parts.append(resume.experience_level)
    if resume.experience_years is not None:
        parts.append(f"{resume.experience_years} years stated")
    if not parts:
        return "Not specified on resume (skill is unlisted/unverified)"
    return f"{', '.join(parts)} (skill is unlisted/unverified on resume)"


def _resource_for_skill(skill: str) -> LearningResource:
    """Return a verified official resource or an unlinked resource name."""
    norm = normalize_skill(skill)
    if norm in OFFICIAL_RESOURCES:
        title, url = OFFICIAL_RESOURCES[norm]
        return LearningResource(
            skill=skill,
            title=title,
            url=url,
            resource_type="documentation",
        )
    return LearningResource(
        skill=skill,
        title=f"{skill} Official Documentation & Getting Started Guide",
        url=None,
        resource_type="documentation",
    )


def build_skill_gap_result(resume: ResumeData, job: JobData) -> SkillGapResult:
    """Compare `ResumeData` and `JobData` to produce a personalized `SkillGapResult`.

    Args:
        resume: Structured candidate resume data (`ResumeData`).
        job: Selected job listing (`JobData`).

    Returns:
        Validated `SkillGapResult` with prioritized missing skills, grounded
        recommendations, trustworthy learning resources, and a phased roadmap.

    Raises:
        TypeError: If `resume` is not `ResumeData` or `job` is not `JobData`.
        ValueError: If `job.job_id` is empty.
    """
    if not isinstance(resume, ResumeData):
        raise TypeError("resume must be a ResumeData instance.")
    if not isinstance(job, JobData):
        raise TypeError("job must be a JobData instance.")
    if not job.job_id or not job.job_id.strip():
        raise ValueError("job.job_id must be a non-empty string.")

    if not job.required_skills:
        return SkillGapResult(
            job_id=job.job_id,
            missing_skills=[],
            recommendations=[
                "The selected job listing did not specify structured required_skills; "
                "no automated skill gaps could be identified."
            ],
            learning_resources=[],
            roadmap=[],
        )

    missing = identify_missing_skills(resume, job)
    if not missing:
        return SkillGapResult(
            job_id=job.job_id,
            missing_skills=[],
            recommendations=[
                "All listed required_skills for this role appear on your resume. "
                "Focus on reviewing project examples and role-specific interview preparation."
            ],
            learning_resources=[],
            roadmap=[],
        )

    prioritized = prioritize_missing_skills(missing, job)
    level_note = _candidate_level_note(resume)

    recommendations: list[str] = []
    if not resume.skills and not resume.projects:
        recommendations.append(
            "No skills or projects were listed on the resume, so all job required_skills "
            "are treated as unlisted/unverified skills to review or learn."
        )
    else:
        recommendations.append(
            f"Identified {len(prioritized)} unlisted/unverified required skill(s) for "
            f"{job.title} at {job.company}. Focus on them in priority order."
        )

    if job.experience_requirements:
        recommendations.append(
            f"Job experience requirement: {job.experience_requirements}. "
            f"Candidate baseline: {level_note}."
        )

    learning_resources: list[LearningResource] = []
    roadmap: list[RoadmapStep] = []

    for idx, skill in enumerate(prioritized, start=1):
        category = categorize_skill(skill)
        duration = ESTIMATED_DURATION_BY_CATEGORY.get(category, "1–2 weeks (part-time)")
        why_required = _extract_why_required(skill, job)
        topics = DEFAULT_TOPICS_BY_CATEGORY.get(
            category, DEFAULT_TOPICS_BY_CATEGORY["Tools & Other Technical Skills"]
        )

        learning_resources.append(_resource_for_skill(skill))
        roadmap.append(
            RoadmapStep(
                phase=f"Step {idx} ({duration}) — {category}",
                focus_skills=[skill],
                action_items=[
                    f"Why required: {why_required}",
                    f"Current candidate baseline: {level_note}",
                    f"Core topics: {'; '.join(topics)}",
                ],
                suggested_project=(
                    f"Build a small hands-on mini-project applying {skill} in the context "
                    f"of {job.title} and add tests or a short README."
                ),
            )
        )

    return SkillGapResult(
        job_id=job.job_id,
        missing_skills=prioritized,
        recommendations=recommendations,
        learning_resources=learning_resources,
        roadmap=roadmap,
    )


def build_learning_roadmap(
    resume: ResumeData,
    match_result: MatchResult,
    job: Optional[JobData] = None,
) -> SkillGapResult:
    """Generate a `SkillGapResult` from a `ResumeData` and `MatchResult` (or `JobData`)."""
    if job is not None:
        return build_skill_gap_result(resume, job)

    synthetic_job = JobData(
        job_id=match_result.job_id,
        title="Target Role",
        company="Target Company",
        description="",
        required_skills=match_result.missing_skills,
    )
    return build_skill_gap_result(resume, synthetic_job)
