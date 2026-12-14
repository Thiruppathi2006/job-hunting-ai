# Agent 01 — Resume Parser Agent (`resume_parser`)

**Owner:** Member 1 (Resume Intelligence)

## Purpose
Extracts raw text from uploaded **PDF** and **DOCX** resumes and uses **Google Gemini** + **Pydantic** (`shared.schemas.ResumeData`) to produce a structured, grounded JSON representation of the candidate's profile without inventing missing information.

---

## Architecture

1. **Document Extraction (`resume_parser/tools.py`)**
   - `extract_text_from_resume(file_path: str) -> str`
   - Validates file existence, regular file type, and supported extensions (`.pdf`, `.docx`).
   - Extracts text in memory using `pypdf` (for PDFs) and `python-docx` (for DOCX paragraphs and tables).
   - Raises clear `FileNotFoundError` or `ValueError` exceptions for missing, empty, encrypted, or corrupted files.
2. **Gemini & ADK Agent (`resume_parser/agent.py`)**
   - `resume_parser_agent`: Google ADK `LlmAgent` configured with `settings.gemini_model`, `output_schema=ResumeData`, `output_key="resume_data"`, and `tools=[extract_text_from_resume]`.
   - `parse_resume_text(resume_text: str, client=None) -> ResumeData`: Parses extracted text via Gemini structured output.
   - `parse_resume_file(file_path: str, client=None) -> ResumeData`: Convenience wrapper that extracts text and parses it into `ResumeData`.
3. **Schema (`resume_parser/schemas.py`)**
   - Re-exports `ResumeData` from `shared/schemas.py`.

---

## Input Format
- **File path** to a `.pdf` or `.docx` resume (for `extract_text_from_resume` / `parse_resume_file`), **or**
- **Plain extracted text** (`str`) passed to `parse_resume_text` or `resume_parser_agent`.

---

## Output JSON Example

```json
{
  "name": "Thiruppathi K",
  "education": [
    {
      "institution": "Anna University",
      "degree": "B.E.",
      "field_of_study": "Computer Science",
      "start_year": "2022",
      "end_year": "2026"
    }
  ],
  "skills": ["Python", "FastAPI", "PostgreSQL", "Docker"],
  "projects": [
    {
      "name": "Job Hunting AI",
      "description": "Multi-agent resume matcher using ADK",
      "technologies": ["Python", "Google ADK"]
    }
  ],
  "experience_level": "Entry-Level",
  "experience_years": 0.25,
  "work_experience": [
    {
      "company": "Acme Corp",
      "role": "Software Intern",
      "duration": "May 2025 - Jul 2025",
      "responsibilities": ["Built backend APIs"]
    }
  ],
  "certifications": ["AWS Certified Cloud Practitioner"]
}
```

---

## Installation Requirements
Ensure you are inside the Python 3.12 virtual environment with project dependencies installed:

```bash
cd job-hunting-ai
source .venv/bin/activate
pip install -r requirements.txt
```

For live Gemini parsing, set `GOOGLE_API_KEY` in `.env`.

---

## How to Run Tests

```bash
cd job-hunting-ai
source .venv/bin/activate
pytest tests/test_resume_parser.py -v
```

*(Unit tests mock Gemini calls, so no API key is required to run `pytest`.)*

---

## How to Use the Agent

### Option A: Direct Python Helper
```python
from resume_parser.agent import parse_resume_file

resume_data = parse_resume_file("path/to/resume.pdf")
print(resume_data.model_dump_json(indent=2))
```

### Option B: Inside Google ADK Pipeline
Import `resume_parser_agent` from `resume_parser.agent` and include it as the first stage in `pipeline/agent.py`.
