"""Unit tests for Agent 01 — Resume Parser Agent (Member 1)."""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from docx import Document
from pypdf import PdfWriter

from resume_parser.agent import (
    parse_resume_file,
    parse_resume_text,
    resume_parser_agent,
)
from resume_parser.tools import extract_text_from_resume
from shared.config import settings
from shared.schemas import ResumeData


def _create_sample_pdf(path: Path, text: str) -> Path:
    """Create a minimal valid single-page PDF containing `text`."""
    stream_body = f"BT /F1 12 Tf 72 720 Td ({text}) Tj ET".encode("latin-1")
    objects = [
        b"1 0 obj << /Type /Catalog /Pages 2 0 R >> endobj\n",
        b"2 0 obj << /Type /Pages /Kids [3 0 R] /Count 1 >> endobj\n",
        (
            b"3 0 obj << /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
            b"/Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >> endobj\n"
        ),
        (
            f"4 0 obj << /Length {len(stream_body)} >> stream\n".encode("latin-1")
            + stream_body
            + b"\nendstream endobj\n"
        ),
        b"5 0 obj << /Type /Font /Subtype /Type1 /BaseFont /Helvetica >> endobj\n",
    ]
    buf = bytearray(b"%PDF-1.4\n")
    offsets: list[int] = []
    for obj in objects:
        offsets.append(len(buf))
        buf.extend(obj)
    xref_pos = len(buf)
    buf.extend(f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n".encode("latin-1"))
    for off in offsets:
        buf.extend(f"{off:010d} 00000 n \n".encode("latin-1"))
    buf.extend(
        f"trailer << /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode(
            "latin-1"
        )
    )
    path.write_bytes(bytes(buf))
    return path


def _create_empty_pdf(path: Path) -> Path:
    """Create a valid PDF with a blank page and no text."""
    writer = PdfWriter()
    writer.add_blank_page(width=612, height=792)
    with path.open("wb") as f:
        writer.write(f)
    return path


def _create_sample_docx(path: Path, paragraphs: list[str], table_rows: list[list[str]] | None = None) -> Path:
    """Create a DOCX file with paragraphs and optional table rows."""
    doc = Document()
    for para in paragraphs:
        doc.add_paragraph(para)
    if table_rows:
        table = doc.add_table(rows=len(table_rows), cols=len(table_rows[0]))
        for r_idx, row in enumerate(table_rows):
            for c_idx, value in enumerate(row):
                table.cell(r_idx, c_idx).text = value
    doc.save(str(path))
    return path


def _mock_gemini_client(response_json: str) -> MagicMock:
    """Return a mocked google.genai.Client returning `response_json`."""
    client = MagicMock()
    client.models.generate_content.return_value = SimpleNamespace(
        parsed=None,
        text=response_json,
    )
    return client


def test_valid_pdf_extraction(tmp_path: Path) -> None:
    """extract_text_from_resume extracts text from a valid PDF."""
    pdf_path = _create_sample_pdf(tmp_path / "resume.pdf", "Alex Rivera Python Developer")
    extracted = extract_text_from_resume(str(pdf_path))
    assert "Alex Rivera" in extracted
    assert "Python Developer" in extracted


def test_valid_docx_extraction(tmp_path: Path) -> None:
    """extract_text_from_resume extracts paragraphs and table cells from DOCX."""
    docx_path = _create_sample_docx(
        tmp_path / "resume.docx",
        paragraphs=["Priya Nair", "Backend Engineer with FastAPI and PostgreSQL"],
        table_rows=[["Skill", "Level"], ["Python", "Advanced"]],
    )
    extracted = extract_text_from_resume(str(docx_path))
    assert "Priya Nair" in extracted
    assert "FastAPI" in extracted
    assert "Python | Advanced" in extracted


def test_unsupported_file_extension(tmp_path: Path) -> None:
    """Unsupported extensions like .txt raise ValueError."""
    txt_path = tmp_path / "resume.txt"
    txt_path.write_text("Some resume text", encoding="utf-8")

    with pytest.raises(ValueError, match="Unsupported resume file extension"):
        extract_text_from_resume(str(txt_path))


def test_missing_file(tmp_path: Path) -> None:
    """A nonexistent file path raises FileNotFoundError."""
    missing = tmp_path / "does_not_exist.pdf"
    with pytest.raises(FileNotFoundError, match="Resume file not found"):
        extract_text_from_resume(str(missing))


def test_empty_pdf_and_docx_documents(tmp_path: Path) -> None:
    """Empty PDF and empty DOCX files raise ValueError."""
    empty_pdf = _create_empty_pdf(tmp_path / "empty.pdf")
    with pytest.raises(ValueError, match="contains no extractable text"):
        extract_text_from_resume(str(empty_pdf))

    empty_docx = _create_sample_docx(tmp_path / "empty.docx", paragraphs=["   "])
    with pytest.raises(ValueError, match="contains no extractable text"):
        extract_text_from_resume(str(empty_docx))


def test_corrupted_pdf_and_docx(tmp_path: Path) -> None:
    """Corrupted PDF and DOCX files raise ValueError with a clear message."""
    bad_pdf = tmp_path / "corrupt.pdf"
    bad_pdf.write_bytes(b"not-a-valid-pdf-stream")
    with pytest.raises(ValueError, match="Failed to read PDF file"):
        extract_text_from_resume(str(bad_pdf))

    bad_docx = tmp_path / "corrupt.docx"
    bad_docx.write_bytes(b"not-a-valid-zip-docx")
    with pytest.raises(ValueError, match="Failed to read DOCX file"):
        extract_text_from_resume(str(bad_docx))


def test_resume_data_validation_with_mocked_gemini(tmp_path: Path) -> None:
    """parse_resume_file validates structured ResumeData from mocked Gemini output."""
    docx_path = _create_sample_docx(
        tmp_path / "candidate.docx",
        paragraphs=[
            "Thiruppathi K",
            "B.E. Computer Science, Anna University (2022 - 2026)",
            "Skills: Python, FastAPI, PostgreSQL, Docker",
            "Project: Job Hunting AI - Multi-agent resume matcher using ADK",
            "Internship: Software Intern at Acme Corp (May 2025 - Jul 2025)",
            "Certification: AWS Certified Cloud Practitioner",
        ],
    )

    payload = ResumeData(
        name="Thiruppathi K",
        education=[
            {
                "institution": "Anna University",
                "degree": "B.E.",
                "field_of_study": "Computer Science",
                "start_year": "2022",
                "end_year": "2026",
            }
        ],
        skills=["Python", "FastAPI", "PostgreSQL", "Docker"],
        projects=[
            {
                "name": "Job Hunting AI",
                "description": "Multi-agent resume matcher using ADK",
                "technologies": ["Python", "Google ADK"],
            }
        ],
        experience_level="Entry-Level",
        experience_years=0.25,
        work_experience=[
            {
                "company": "Acme Corp",
                "role": "Software Intern",
                "duration": "May 2025 - Jul 2025",
                "responsibilities": ["Built backend APIs"],
            }
        ],
        certifications=["AWS Certified Cloud Practitioner"],
    ).model_dump_json()

    mock_client = _mock_gemini_client(payload)
    result = parse_resume_file(str(docx_path), client=mock_client)

    assert isinstance(result, ResumeData)
    assert result.name == "Thiruppathi K"
    assert result.skills == ["Python", "FastAPI", "PostgreSQL", "Docker"]
    assert len(result.education) == 1
    assert result.education[0].institution == "Anna University"
    assert len(result.projects) == 1
    assert len(result.work_experience) == 1
    assert result.certifications == ["AWS Certified Cloud Practitioner"]
    mock_client.models.generate_content.assert_called_once()


def test_missing_candidate_information_not_invented() -> None:
    """Sparse resume output preserves nulls and empty lists without inventing data."""
    sparse_json = (
        '{"name": null, "education": [], "skills": ["Python"], '
        '"projects": [], "experience_level": null, "experience_years": null, '
        '"work_experience": [], "certifications": []}'
    )
    mock_client = _mock_gemini_client(sparse_json)

    result = parse_resume_text("Skills: Python", client=mock_client)

    assert result.name is None
    assert result.experience_level is None
    assert result.experience_years is None
    assert result.education == []
    assert result.projects == []
    assert result.work_experience == []
    assert result.certifications == []
    assert result.skills == ["Python"]


def test_adk_resume_parser_agent_configuration() -> None:
    """Verify resume_parser_agent is configured cleanly for Google ADK."""
    assert resume_parser_agent.name == "resume_parser_agent"
    assert resume_parser_agent.model == settings.gemini_model
    assert resume_parser_agent.output_schema is ResumeData
    assert resume_parser_agent.output_key == "resume_data"
    assert extract_text_from_resume in resume_parser_agent.tools
