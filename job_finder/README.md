# Agent 02 — Job Finder Agent (`job_finder`)

**Owner:** Member 2 (Job Intelligence)

## Purpose
Queries live job search APIs (JSearch or Adzuna) based on the user's preferred job role and location, returning deduplicated, real job listings as structured `JobData` objects.

## Responsibilities
- Integrate JSearch API or Adzuna API.
- Search real, currently available job postings by role and location.
- Extract title, company, location, description, required skills, salary, posted date, and application URL.
- Deduplicate listings and return validated `JobData` (`shared.schemas.JobData`).

## Files
- `agent.py`: Google ADK `job_finder_agent` definition.
- `tools.py`: API client and deduplication utilities.
- `schemas.py`: Re-exports/extends `JobData`.
