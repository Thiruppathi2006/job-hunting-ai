# Agent 04 — Skill Gap & Roadmap Agent (`skill_gap`)

**Owner:** Member 2 (Job Intelligence)

## Purpose
Compares a candidate's `shared.schemas.ResumeData` against a selected `shared.schemas.JobData` to identify unlisted/missing required skills and generate a practical, realistic learning roadmap (`shared.schemas.SkillGapResult`) without inventing candidate qualifications or unverified resource URLs.

---

## Input & Output
- **Input:** `ResumeData` (skills, projects, experience_level, experience_years) and `JobData` (job_id, title, description, required_skills, experience_requirements).
- **Output:** `SkillGapResult` containing `job_id`, `missing_skills`, `recommendations`, `learning_resources` (`LearningResource`), and `roadmap` (`RoadmapStep`).

---

## Architecture
1. **`skill_gap/roadmap.py`**
   - `normalize_skill()`, `deduplicate_skills()`, `categorize_skill()`
   - `identify_missing_skills()`, `prioritize_missing_skills()`
   - `build_skill_gap_result(resume, job) -> SkillGapResult` and `build_learning_roadmap(resume, match_result, job=None)`
2. **`skill_gap/agent.py`**
   - `skill_gap_agent`: Google ADK `LlmAgent` configured with `settings.gemini_model`, `output_schema=SkillGapResult`, `output_key="skill_gap_result"`, and `tools=[build_skill_gap_result]`.
   - `analyze_skill_gap(resume, job, client=None, use_llm=False) -> SkillGapResult`
3. **`skill_gap/schemas.py`**
   - Re-exports `SkillGapResult` from `shared/schemas.py`.

---

## Skill Gap Methodology
1. **Normalization & Deduplication:** Normalizes case, whitespace, and common aliases (`postgres` → `postgresql`, `k8s` → `kubernetes`) across `resume.skills`, `resume.projects[].technologies`, and `job.required_skills`.
2. **Fair Interpretation:** Absent skills are described as *unlisted or unverified on the resume*, never as proof the candidate cannot use them.
3. **Categorization:** Classifies missing skills into *Programming Languages*, *Frameworks & Libraries*, *Databases*, *Cloud*, *DevOps & Infrastructure*, or *Tools & Other Technical Skills*.
4. **Prioritization:** Orders missing skills by prominence in `job.title` and `job.description`, then by technical category priority.

---

## Roadmap Generation
For each prioritized missing skill, a `RoadmapStep` and `LearningResource` are created with:
- Realistic part-time duration estimate by category (without promising guaranteed outcomes).
- Grounded reason why the job requires the skill (extracted from `job.description` when present).
- Candidate's current baseline from `ResumeData.experience_level` / `experience_years`.
- Recommended core learning topics and a practical mini-project.
- Official documentation URL when verified (`OFFICIAL_RESOURCES`), or an unlinked resource title (`url=None`) when no verified URL is known.

---

## Example Result (`SkillGapResult` JSON)

```json
{
  "job_id": "job-404",
  "missing_skills": ["FastAPI", "PostgreSQL", "Docker"],
  "recommendations": [
    "Identified 3 unlisted/unverified required skill(s) for FastAPI Backend Engineer at CloudScale. Focus on them in priority order."
  ],
  "learning_resources": [
    {
      "skill": "FastAPI",
      "title": "FastAPI Official Documentation",
      "url": "https://fastapi.tiangolo.com/",
      "resource_type": "documentation"
    }
  ],
  "roadmap": [
    {
      "phase": "Step 1 (2–3 weeks (part-time)) — Frameworks & Libraries",
      "focus_skills": ["FastAPI"],
      "action_items": [
        "Why required: Build FastAPI microservices backed by PostgreSQL and Docker.",
        "Current candidate baseline: Entry-Level, 1.0 years stated (skill is unlisted/unverified on resume)",
        "Core topics: Core architecture, routing/components, and configuration; Input validation, testing, and error handling"
      ],
      "suggested_project": "Build a small hands-on mini-project applying FastAPI in the context of FastAPI Backend Engineer and add tests or a short README."
    }
  ]
}
```

---

## Test Commands

```bash
cd job-hunting-ai
source .venv/bin/activate
pytest tests/test_skill_gap.py -v
```
