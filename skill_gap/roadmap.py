"""Learning roadmap generation utilities — Member 2.

Placeholder module for Member 2's independent implementation.
"""

from shared.schemas import MatchResult, ResumeData, SkillGapResult


def build_learning_roadmap(
    resume: ResumeData,
    match_result: MatchResult,
) -> SkillGapResult:
    """Generate a personalized skill gap analysis and learning roadmap.

    Args:
        resume: Structured candidate resume data.
        match_result: Match evaluation for a target job.

    Returns:
        Structured SkillGapResult with recommendations, resources, and roadmap.
    """
    raise NotImplementedError("Skill gap roadmap generation is owned by Member 2.")
