# Agent 03 — Match & Scoring Agent (`match_scoring`)

**Owner:** Member 1 (Resume Intelligence)

## Purpose
Evaluates how well a parsed candidate resume (`shared.schemas.ResumeData`) matches a real job listing (`shared.schemas.JobData`). All numeric scores are computed deterministically in Python (`0–100`), and Gemini is used only to generate clear, grounded explanations without altering the score.

---

## Scoring Methodology & Weight Distribution

`calculate_match_score(resume: ResumeData, job: JobData) -> MatchResult` uses a 5-part weighted model totaling **100%**:

| Category | Weight | How It Is Evaluated |
| :--- | :---: | :--- |
| **Required technical skills** | **40%** | Case-insensitive, alias-aware, deduplicated overlap between `job.required_skills` and candidate skills/project technologies. |
| **Experience** | **20%** | Compares `resume.experience_years` / `resume.experience_level` against `job.experience_requirements`. |
| **Project relevance** | **15%** | Evaluates `resume.projects` technologies and descriptions against job skills and technical keywords. |
| **Education** | **10%** | Checks `resume.education` against education expectations in the job description. |
| **Tools & technologies** | **15%** | Compares candidate stack against tools and technologies identified in `job.description` and `job.required_skills`. |

### Fairness & Missing-Data Rules
- Skill names are normalized (`Python` == `python`, `postgres` == `postgresql`, `js` == `javascript`) and deduplicated.
- Missing job requirements are never invented; neutral fallback weights are applied and explicitly noted in `reasons`.
- Scores are always clamped to `[0.0, 100.0]`.

---

## Architecture
- **`match_scoring/scoring.py`**: Deterministic Python scoring engine (`calculate_match_score`).
- **`match_scoring/agent.py`**: Google ADK `LlmAgent` (`match_scoring_agent`) and `evaluate_match()` helper that locks the Python-calculated score while optionally enriching `strengths` and `reasons` via Gemini.
- **`match_scoring/schemas.py`**: Re-exports `MatchResult` from `shared/schemas.py`.

---

## Input & Output Examples

### Input
- `ResumeData`: `skills=["Python", "FastAPI"]`, `experience_years=3.0`, `education=[B.S. Computer Science]`
- `JobData`: `job_id="job-101"`, `required_skills=["Python", "FastAPI", "PostgreSQL", "Docker"]`, `experience_requirements="2+ years"`

### Output (`MatchResult` JSON)
```json
{
  "job_id": "job-101",
  "match_score": 65.0,
  "matching_skills": ["Python", "FastAPI"],
  "missing_skills": ["PostgreSQL", "Docker"],
  "strengths": [
    "Matching skills: Python, FastAPI",
    "Meets or exceeds stated experience requirements.",
    "Educational background supports the role."
  ],
  "reasons": [
    "Required skills (20.0/40.0): Matched 2 of 4 required skills.",
    "Experience (20.0/20.0): Candidate has 3.0 years vs 2.0+ years required.",
    "Project relevance (7.5/15.0): Projects align with 2 of 4 job technical terms.",
    "Education (10.0/10.0): Candidate lists relevant degree details.",
    "Tools & technologies (7.5/15.0): Matched 2 of 4 tools/technologies."
  ]
}
```

---

## Testing Instructions

```bash
cd job-hunting-ai
source .venv/bin/activate
pytest tests/test_match_scoring.py -v
```

*(Unit tests use mock data and do not require a Gemini API key.)*
