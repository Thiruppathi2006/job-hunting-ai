"""Document extraction tools for the Resume Parser Agent (Member 1).

Provides safe, in-memory text extraction for PDF (via pypdf) and DOCX
(via python-docx) resume files without persisting uploaded content.
"""

from __future__ import annotations

from pathlib import Path
from zipfile import BadZipFile

from docx import Document
from docx.opc.exceptions import PackageNotFoundError
from pypdf import PdfReader
from pypdf.errors import PdfReadError

SUPPORTED_EXTENSIONS: frozenset[str] = frozenset({".pdf", ".docx"})


def _extract_pdf_text(path: Path) -> str:
    """Extract text from all pages of a PDF file using pypdf."""
    try:
        reader = PdfReader(str(path))
        if reader.is_encrypted:
            raise ValueError(
                f"Cannot read encrypted PDF file: '{path.name}'. Please upload an unencrypted PDF."
            )
        pages_text = [page.extract_text() or "" for page in reader.pages]
    except ValueError:
        raise
    except (PdfReadError, OSError, Exception) as exc:
        raise ValueError(
            f"Failed to read PDF file '{path.name}': the file may be corrupted or unreadable."
        ) from exc

    return "\n".join(line for page in pages_text if (line := page.strip()))


def _extract_docx_text(path: Path) -> str:
    """Extract text from paragraphs and tables of a DOCX file using python-docx."""
    try:
        document = Document(str(path))
    except (BadZipFile, PackageNotFoundError, OSError, Exception) as exc:
        raise ValueError(
            f"Failed to read DOCX file '{path.name}': the file may be corrupted or unreadable."
        ) from exc

    chunks: list[str] = []

    for paragraph in document.paragraphs:
        text = paragraph.text.strip()
        if text:
            chunks.append(text)

    for table in document.tables:
        for row in table.rows:
            row_cells = [cell.text.strip() for cell in row.cells if cell.text.strip()]
            if row_cells:
                chunks.append(" | ".join(row_cells))

    return "\n".join(chunks)


def extract_text_from_resume(file_path: str) -> str:
    """Extract raw text from a PDF or DOCX resume file.

    Args:
        file_path: Path to the resume file (`.pdf` or `.docx`).

    Returns:
        Extracted plain text content from the resume.

    Raises:
        ValueError: If the path is empty, extension is unsupported, file is
            not a regular file, document is empty, or file is corrupted.
        FileNotFoundError: If the specified file does not exist.
    """
    if not file_path or not isinstance(file_path, str):
        raise ValueError("A valid resume file path must be provided.")

    path = Path(file_path)

    if not path.exists():
        raise FileNotFoundError(f"Resume file not found: '{file_path}'.")

    if not path.is_file():
        raise ValueError(f"Resume path is not a file: '{file_path}'.")

    extension = path.suffix.lower()
    if extension not in SUPPORTED_EXTENSIONS:
        supported = ", ".join(sorted(SUPPORTED_EXTENSIONS))
        raise ValueError(
            f"Unsupported resume file extension '{extension or '(none)'}'. "
            f"Supported formats: {supported}."
        )

    if extension == ".pdf":
        extracted = _extract_pdf_text(path)
    else:
        extracted = _extract_docx_text(path)

    cleaned = extracted.strip()
    if not cleaned:
        raise ValueError(
            f"Resume file '{path.name}' contains no extractable text. "
            "Please upload a text-based PDF or DOCX document."
        )

    return cleaned
