"""Shared Pydantic data contracts for the Job Hunting Multi-Agent AI System.

Both Member 1 (Resume Intelligence) and Member 2 (Job Intelligence) depend on
these schemas to exchange structured data cleanly across agents.
"""

from __future__ import annotations

from typing import Optional

from pydantic import BaseModel, Field


class EducationEntry(BaseModel):
    """Structured education record extracted from a candidate resume."""

    institution: Optional[str] = Field(
        default=None, description="Name of the school, college, or university."
    )
    degree: Optional[str] = Field(
        default=None, description="Degree or qualification obtained."
    )
    field_of_study: Optional[str] = Field(
        default=None, description="Major or specialization."
    )
    start_year: Optional[str] = Field(default=None, description="Start year.")
    end_year: Optional[str] = Field(
        default=None, description="Graduation or expected graduation year."
    )


class ProjectEntry(BaseModel):
    """Structured project record extracted from a candidate resume."""

    name: str = Field(description="Project title.")
    description: Optional[str] = Field(
        default=None, description="Brief summary of what the project does."
    )
    technologies: list[str] = Field(
        default_factory=list,
        description="Technologies, frameworks, or tools used in the project.",
    )


class WorkExperienceEntry(BaseModel):
    """Structured work or internship experience record."""

    company: Optional[str] = Field(default=None, description="Employer name.")
    role: Optional[str] = Field(default=None, description="Job title or role.")
    duration: Optional[str] = Field(
        default=None, description="Employment duration (e.g., 'Jan 2023 - May 2024')."
    )
    responsibilities: list[str] = Field(
        default_factory=list,
        description="Key responsibilities or achievements.",
    )


class ResumeData(BaseModel):
    """Structured representation of a parsed candidate resume (Agent 01 output)."""

    name: Optional[str] = Field(default=None, description="Candidate full name.")
    education: list[EducationEntry] = Field(
        default_factory=list, description="List of educational qualifications."
    )
    skills: list[str] = Field(
        default_factory=list,
        description="Normalized list of technical and domain skills.",
    )
    projects: list[ProjectEntry] = Field(
        default_factory=list, description="List of candidate projects."
    )
    experience_level: Optional[str] = Field(
        default=None,
        description="Inferred experience tier (e.g., 'Entry-Level', 'Mid-Level', 'Senior').",
    )
    experience_years: Optional[float] = Field(
        default=None,
        ge=0.0,
        description="Total estimated years of relevant experience.",
    )
    work_experience: list[WorkExperienceEntry] = Field(
        default_factory=list, description="List of work/internship roles."
    )
    certifications: list[str] = Field(
        default_factory=list, description="Professional certifications."
    )


class JobData(BaseModel):
    """Structured representation of a real job listing (Agent 02 output)."""

    job_id: str = Field(description="Unique identifier for the job listing.")
    title: str = Field(description="Job title.")
    company: str = Field(description="Hiring company name.")
    location: Optional[str] = Field(default=None, description="Job location.")
    description: str = Field(description="Full job description text.")
    required_skills: list[str] = Field(
        default_factory=list,
        description="Skills extracted or required by the job posting.",
    )
    experience_requirements: Optional[str] = Field(
        default=None,
        description="Experience requirements stated in the job posting.",
    )
    salary: Optional[str] = Field(
        default=None, description="Salary range or compensation if provided."
    )
    apply_url: Optional[str] = Field(
        default=None, description="Direct URL to apply for the job."
    )
    posted_date: Optional[str] = Field(
        default=None, description="Date the job was posted."
    )


class MatchResult(BaseModel):
    """Resume-to-job match evaluation result (Agent 03 output)."""

    job_id: str = Field(description="ID of the evaluated job listing.")
    match_score: float = Field(
        ge=0.0,
        le=100.0,
        description="Transparent 0–100 match score.",
    )
    matching_skills: list[str] = Field(
        default_factory=list,
        description="Skills present in both the resume and job requirements.",
    )
    missing_skills: list[str] = Field(
        default_factory=list,
        description="Required skills missing from the candidate resume.",
    )
    strengths: list[str] = Field(
        default_factory=list,
        description="Candidate strengths relevant to this job.",
    )
    reasons: list[str] = Field(
        default_factory=list,
        description="Clear explanations for the assigned match score.",
    )


class LearningResource(BaseModel):
    """Recommended learning resource for closing a skill gap."""

    skill: str = Field(description="Target skill addressed by this resource.")
    title: str = Field(description="Resource title or course name.")
    url: Optional[str] = Field(default=None, description="Resource URL if available.")
    resource_type: Optional[str] = Field(
        default=None, description="Type such as 'documentation', 'course', or 'project'."
    )


class RoadmapStep(BaseModel):
    """Single milestone in a personalized learning roadmap."""

    phase: str = Field(description="Phase or week label (e.g., 'Week 1-2').")
    focus_skills: list[str] = Field(
        default_factory=list, description="Skills targeted in this phase."
    )
    action_items: list[str] = Field(
        default_factory=list, description="Concrete study or practice tasks."
    )
    suggested_project: Optional[str] = Field(
        default=None, description="Practical project idea for this phase."
    )


class SkillGapResult(BaseModel):
    """Skill gap analysis and personalized learning roadmap (Agent 04 output)."""

    job_id: str = Field(description="ID of the target job listing.")
    missing_skills: list[str] = Field(
        default_factory=list, description="Technical and qualification gaps."
    )
    recommendations: list[str] = Field(
        default_factory=list,
        description="Actionable recommendations to improve job readiness.",
    )
    learning_resources: list[LearningResource] = Field(
        default_factory=list, description="Curated learning resources."
    )
    roadmap: list[RoadmapStep] = Field(
        default_factory=list, description="Step-by-step personalized learning roadmap."
    )
