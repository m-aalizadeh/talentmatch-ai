from app.services.resume_extractor import extract_text
from app.services.skill_extractor import extract_skills
from app.services.text_preprocessor import normalize_text


def process_resume(file_path: str) -> dict:
    """
    Extract and preprocess resume text.
    """

    raw_text = extract_text(file_path)
    cleaned_text = normalize_text(raw_text)
    skills = extract_skills(cleaned_text)
    return {
        "raw_text": raw_text,
        "cleaned_text": cleaned_text,
        "character_count": len(cleaned_text),
        "skills": skills,
    }
