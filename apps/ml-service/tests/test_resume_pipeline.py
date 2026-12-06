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


def test_process_resume_extracts_skills():
    file_path = RESUMES_DIR / "resume_1_alex.pdf"

    result = process_resume(str(file_path))

    assert "skills" in result
    assert isinstance(result["skills"], list)
    assert len(result["skills"]) > 0

    skill_names = [skill["name"] for skill in result["skills"]]

    assert "JavaScript" in skill_names
    assert "React" in skill_names


def test_process_resume_skills_have_categories():
    file_path = RESUMES_DIR / "resume_1_alex.pdf"

    result = process_resume(str(file_path))

    for skill in result["skills"]:
        assert "name" in skill
        assert "category" in skill
