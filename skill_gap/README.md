# Agent 04 — Skill Gap & Roadmap Agent (`skill_gap`)

**Owner:** Member 2 (Job Intelligence)

## Purpose
Analyzes missing skills and qualification gaps from `ResumeData` and `MatchResult` to generate actionable recommendations, learning resources, and a personalized learning roadmap.

## Responsibilities
- Identify missing technical skills and experience/qualification gaps.
- Recommend curated learning resources and practical portfolio projects.
- Build a phased, personalized learning roadmap.
- Return validated `SkillGapResult` (`shared.schemas.SkillGapResult`).

## Files
- `agent.py`: Google ADK `skill_gap_agent` definition.
- `roadmap.py`: Roadmap generation logic and helpers.
- `schemas.py`: Re-exports/extends `SkillGapResult`.
