"""Resume Parser Agent (Agent 01) — Member 1.

Defines the Google ADK `resume_parser_agent` and helper functions to convert
raw resume text or PDF/DOCX files into validated `ResumeData` JSON.
"""

from __future__ import annotations

from typing import Optional

from google import genai
from google.adk.agents import LlmAgent
from google.genai import types

from resume_parser.tools import extract_text_from_resume
from shared.config import settings
from shared.schemas import ResumeData

RESUME_PARSER_INSTRUCTION = """
You are the Resume Parser Agent (Agent 01) in a multi-agent job hunting system.

Your task is to analyze extracted resume text (or extract text first using
`extract_text_from_resume` if a file path is provided) and produce a structured
`ResumeData` JSON object.

Extract the following fields accurately:
1. `name`: Candidate's full name if stated, otherwise null.
2. `education`: List of education entries (`institution`, `degree`, `field_of_study`,
   `start_year`, `end_year`).
3. `skills`: Normalized list of technical skills, including programming languages,
   frontend and backend technologies, databases, cloud/DevOps tools, and relevant
   domain skills explicitly supported by the resume.
4. `projects`: List of academic, personal, or portfolio projects (`name`,
   `description`, `technologies`).
5. `experience_level`: Inferred tier (e.g., 'Entry-Level', 'Junior', 'Mid-Level',
   'Senior') only when reasonably supported by the resume, otherwise null.
6. `experience_years`: Total years of professional work experience as a number
   ONLY when explicitly stated or directly calculable from employment dates;
   otherwise null.
7. `work_experience`: List of professional employment or internship entries
   (`company`, `role`, `duration`, `responsibilities`).
8. `certifications`: List of professional certifications explicitly mentioned.

Strict rules:
- NEVER invent, guess, or fabricate missing candidate information.
- Use `null` for unavailable scalar fields and `[]` for unavailable list fields.
- Do NOT confuse personal/academic projects with professional `work_experience`.
- Preserve the original meaning and facts of the resume without exaggeration.
- Return valid JSON matching the `ResumeData` schema.
""".strip()


resume_parser_agent = LlmAgent(
    name="resume_parser_agent",
    model=settings.gemini_model,
    description=(
        "Extracts and structures candidate information, technical skills, "
        "projects, education, work experience, and certifications from a resume "
        "into a validated ResumeData schema."
    ),
    instruction=RESUME_PARSER_INSTRUCTION,
    tools=[extract_text_from_resume],
    output_schema=ResumeData,
    output_key="resume_data",
    generate_content_config=types.GenerateContentConfig(temperature=0.0),
)


def parse_resume_text(
    resume_text: str,
    client: Optional[genai.Client] = None,
) -> ResumeData:
    """Parse extracted resume text into a validated `ResumeData` object via Gemini.

    Args:
        resume_text: Plain text extracted from a candidate resume.
        client: Optional pre-configured `google.genai.Client` (useful for testing).

    Returns:
        Validated `ResumeData` instance.

    Raises:
        ValueError: If `resume_text` is empty, `GOOGLE_API_KEY` is missing when
            creating a default client, or the Gemini response cannot be parsed.
    """
    if not resume_text or not resume_text.strip():
        raise ValueError("Resume text cannot be empty.")

    if client is None:
        if not settings.google_api_key:
            raise ValueError(
                "GOOGLE_API_KEY is not set. Please configure it in your .env file."
            )
        client = genai.Client(api_key=settings.google_api_key)

    response = client.models.generate_content(
        model=settings.gemini_model,
        contents=f"{RESUME_PARSER_INSTRUCTION}\n\n---\nRESUME TEXT:\n{resume_text}",
        config=types.GenerateContentConfig(
            temperature=0.0,
            response_mime_type="application/json",
            response_schema=ResumeData,
        ),
    )

    if getattr(response, "parsed", None) is not None and isinstance(
        response.parsed, ResumeData
    ):
        return response.parsed

    raw_text = getattr(response, "text", None)
    if not raw_text:
        raise ValueError("Gemini returned an empty response while parsing resume text.")

    return ResumeData.model_validate_json(raw_text)


def parse_resume_file(
    file_path: str,
    client: Optional[genai.Client] = None,
) -> ResumeData:
    """Extract text from a PDF/DOCX resume file and parse it into `ResumeData`.

    Args:
        file_path: Path to the `.pdf` or `.docx` resume file.
        client: Optional pre-configured `google.genai.Client` (useful for testing).

    Returns:
        Validated `ResumeData` instance.
    """
    extracted_text = extract_text_from_resume(file_path)
    return parse_resume_text(extracted_text, client=client)
