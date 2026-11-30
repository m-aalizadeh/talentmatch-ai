from pathlib import Path

import pytest
from app.services.resume_extractor import (
    ResumeExtractionError,
    extract_text,
)
from docx import Document
from reportlab.pdfgen import canvas

RESUMES_DIR = Path(__file__).parent / "fixtures" / "resumes"


@pytest.fixture
def pdf_file(tmp_path: Path) -> Path:
    file_path = tmp_path / "resume.pdf"

    pdf = canvas.Canvas(str(file_path))
    pdf.drawString(100, 750, "Alex Morgan")
    pdf.drawString(100, 720, "Senior Frontend Engineer")
    pdf.drawString(100, 690, "Skills: React, TypeScript, Next.js")
    pdf.save()

    return file_path


@pytest.fixture
def docx_file(tmp_path: Path) -> Path:
    file_path = tmp_path / "resume.docx"

    document = Document()
    document.add_heading("Priya Shah", level=1)
    document.add_paragraph("Backend Software Engineer")
    document.add_paragraph("Skills: Python, NestJS, FastAPI")
    document.save(file_path)

    return file_path


def test_extract_pdf(pdf_file: Path):
    text = extract_text(str(pdf_file))

    assert "Alex Morgan" in text
    assert "Senior Frontend Engineer" in text
    assert "React" in text


def test_extract_docx(docx_file: Path):
    text = extract_text(str(docx_file))

    assert "Priya Shah" in text
    assert "Backend Software Engineer" in text
    assert "FastAPI" in text


def test_file_not_found():
    with pytest.raises(ResumeExtractionError):
        extract_text("non_existing_resume.pdf")


def test_unsupported_extension(tmp_path: Path):
    file_path = tmp_path / "resume.txt"
    file_path.write_text("Sample resume")

    with pytest.raises(ResumeExtractionError):
        extract_text(str(file_path))


def test_empty_pdf(tmp_path: Path):
    file_path = tmp_path / "empty.pdf"

    pdf = canvas.Canvas(str(file_path))
    pdf.save()

    with pytest.raises(ResumeExtractionError):
        extract_text(str(file_path))


def test_extract_sample_resumes():
    resume_files = list(RESUMES_DIR.glob("*"))

    assert len(resume_files) == 6

    for resume_file in resume_files:
        text = extract_text(str(resume_file))

        print(f"\n{'=' * 60}")
        print(f"File: {resume_file.name}")
        print(f"Extracted characters: {len(text)}")
        print(f"Preview:\n{text[:500]}")

        assert len(text) > 100
