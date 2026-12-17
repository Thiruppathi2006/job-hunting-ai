# Agent 02 — Job Finder Agent (`job_finder`)

**Owner:** Member 2 (Job Intelligence)

## Purpose
Searches for **real, currently available** job listings matching a candidate's preferred job role, preferred location, and optional skills using the **JSearch API (RapidAPI)**, returning deduplicated `shared.schemas.JobData` objects without inventing any job details.

---

## Architecture
1. **API Integration & Deduplication (`job_finder/tools.py`)**
   - `search_jobs(role, location="", skills=None, num_results=10, ...) -> list[JobData]`
   - Calls `https://{JSEARCH_API_HOST}/search` with RapidAPI headers.
   - Extracts verified fields (`job_id`, `title`, `company`, `location`, `description`, `required_skills`, `experience_requirements`, `salary`, `apply_url`, `posted_date`).
   - Deduplicates results via `deduplicate_jobs()` by `job_id` and normalized `(title, company, location)`.
   - Handles missing/invalid credentials, rate limits (`429`), HTTP errors, timeouts, network errors, malformed JSON, empty results, and missing optional fields.
2. **Google ADK Agent (`job_finder/agent.py`)**
   - `job_finder_agent`: `google.adk.agents.LlmAgent` configured with `settings.gemini_model`, `output_schema=list[JobData]`, `output_key="job_listings"`, and `tools=[search_jobs]`.
   - `find_jobs(...)`: Direct Python helper delegating to `search_jobs(...)`.
3. **Schema (`job_finder/schemas.py`)**
   - Re-exports `JobData` from `shared/schemas.py`.

---

## API Configuration Required
Add your RapidAPI JSearch credentials to `.env` (never commit `.env`):

```dotenv
JSEARCH_API_KEY=your_jsearch_api_key_here
JSEARCH_API_HOST=jsearch.p.rapidapi.com
```

If `JSEARCH_API_KEY` is missing or invalid, `search_jobs()` raises an explicit `ValueError` or `PermissionError` rather than returning fake listings.

---

## Output Example (`JobData` JSON)

```json
[
  {
    "job_id": "jsearch-001",
    "title": "Backend Python Developer",
    "company": "Acme Cloud",
    "location": "Bengaluru, KA, IN",
    "description": "We are hiring a Backend Python Developer experienced in Python, FastAPI, PostgreSQL, and Docker.",
    "required_skills": ["Python", "FastAPI", "PostgreSQL", "Docker"],
    "experience_requirements": "2+ years",
    "salary": "INR 1,200,000 - 1,800,000 / year",
    "apply_url": "https://example.com/apply/jsearch-001",
    "posted_date": "2026-12-10T09:00:00.000Z"
  }
]
```

---

## Testing Instructions

```bash
cd job-hunting-ai
source .venv/bin/activate
pytest tests/test_job_finder.py -v
```

*(All unit tests mock `requests.get`, so no live JSearch API key or paid API call is required.)*
