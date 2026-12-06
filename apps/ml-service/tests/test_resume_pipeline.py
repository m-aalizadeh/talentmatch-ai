from pathlib import Path

from app.services.resume_pipeline import process_resume

RESUMES_DIR = Path(__file__).parent / "fixtures" / "resumes"


def test_process_pdf_resume():
    file_path = RESUMES_DIR / "resume_1_alex.pdf"

    result = process_resume(str(file_path))

    assert result["raw_text"]
    assert result["cleaned_text"]
    assert result["character_count"] > 100

    assert result["raw_text"].strip() != ""
    assert result["cleaned_text"] == result["cleaned_text"].strip()


def test_process_docx_resume():
    file_path = RESUMES_DIR / "resume_2_priya.docx"

    result = process_resume(str(file_path))

    assert result["raw_text"]
    assert result["cleaned_text"]
    assert result["character_count"] == len(result["cleaned_text"])

    assert "Priya Shah" in result["cleaned_text"]


def test_process_resume_not_found():
    file_path = RESUMES_DIR / "missing_resume.pdf"

    try:
        process_resume(str(file_path))
        assert False, "Expected an exception"
    except Exception as error:
        assert "Resume file not found" in str(error)


def test_process_resume_extracts_text():
    file_path = RESUMES_DIR / "resume_1_alex.pdf"

    result = process_resume(str(file_path))

    assert "raw_text" in result
    assert "cleaned_text" in result
    assert "character_count" in result

    assert isinstance(result["raw_text"], str)
    assert isinstance(result["cleaned_text"], str)
    assert result["raw_text"].strip()
    assert result["cleaned_text"].strip()


def test_process_resume_character_count():
    file_path = RESUMES_DIR / "resume_1_alex.pdf"

    result = process_resume(str(file_path))

    assert result["character_count"] == len(result["cleaned_text"])
