# Job Hunting Multi-Agent AI System (`job-hunting-ai`)

An intelligent multi-agent job hunting assistant built with **Python 3.12**, **Google Agent Development Kit (ADK)**, **Google Gemini**, **Pydantic**, and **Streamlit**.

## Project Objective

The system enables a job seeker to:
1. Upload a resume in **PDF** or **DOCX** format.
2. Specify a preferred **job role** and **location**.
3. Discover **real, currently available** job opportunities via live job APIs.
4. Receive personalized job recommendations with **transparent 0–100 match scores**.
5. Understand **matching skills**, **missing skills**, and qualification gaps.
6. Follow a personalized **learning roadmap** with practical project ideas and resources.

---

## Architecture & Google ADK Pipeline

The system uses four specialized Google ADK agents executed sequentially:

```text
Resume Parser Agent (Agent 01)  [Member 1]
        │
        ▼
Job Finder Agent (Agent 02)     [Member 2]
        │
        ▼
Match & Scoring Agent (Agent 03)[Member 1]
        │
        ▼
Skill Gap & Roadmap Agent (Agent 04) [Member 2]
```

All agents communicate through shared Pydantic data contracts defined in `shared/schemas.py`:
- `ResumeData`
- `JobData`
- `MatchResult`
- `SkillGapResult`

---

## Two-Member Development Ownership

| Component | Owner | Responsibility |
| :--- | :--- | :--- |
| `resume_parser/` & `tests/test_resume_parser.py` | **Member 1** | Agent 01: PDF/DOCX extraction and structured `ResumeData` parsing |
| `match_scoring/` & `tests/test_match_scoring.py` | **Member 1** | Agent 03: Transparent Python 0–100 scoring & Gemini explanations |
| `job_finder/` & `tests/test_job_finder.py` | **Member 2** | Agent 02: JSearch/Adzuna integration, deduplication, `JobData` |
| `skill_gap/` & `tests/test_skill_gap.py` | **Member 2** | Agent 04: Skill gap analysis, resources, and learning roadmap |
| `shared/`, `pipeline/`, `frontend/` | **Shared** | Data contracts, configuration, ADK orchestration, and Streamlit UI |

---

## Project Structure

```text
job-hunting-ai/
├── .env
├── .env.example
├── .gitignore
├── requirements.txt
├── README.md
├── shared/
│   ├── __init__.py
│   ├── schemas.py
│   └── config.py
├── resume_parser/
│   ├── __init__.py
│   ├── agent.py
│   ├── tools.py
│   ├── schemas.py
│   └── README.md
├── job_finder/
│   ├── __init__.py
│   ├── agent.py
│   ├── tools.py
│   ├── schemas.py
│   └── README.md
├── match_scoring/
│   ├── __init__.py
│   ├── agent.py
│   ├── scoring.py
│   ├── schemas.py
│   └── README.md
├── skill_gap/
│   ├── __init__.py
│   ├── agent.py
│   ├── roadmap.py
│   ├── schemas.py
│   └── README.md
├── pipeline/
│   ├── __init__.py
│   └── agent.py
├── frontend/
│   ├── __init__.py
│   └── app.py
├── uploads/
│   └── .gitkeep
├── data/
│   └── .gitkeep
└── tests/
    ├── __init__.py
    ├── test_resume_parser.py
    ├── test_match_scoring.py
    ├── test_job_finder.py
    └── test_skill_gap.py
```

---

## Setup & Installation

1. **Create and activate a Python 3.12 virtual environment**:
   ```bash
   python3.12 -m venv .venv
   source .venv/bin/activate
   ```
2. **Install dependencies**:
   ```bash
   pip install -r requirements.txt
   ```
3. **Configure environment variables**:
   ```bash
   cp .env.example .env
   ```
   Fill in your `GOOGLE_API_KEY` and job search API credentials (`JSEARCH_API_KEY` or `ADZUNA_APP_ID` / `ADZUNA_APP_KEY`).
4. **Run tests**:
   ```bash
   pytest
   ```
