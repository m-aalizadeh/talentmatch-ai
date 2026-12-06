import os
import tempfile

from fastapi import APIRouter, File, HTTPException, UploadFile

from app.schemas.resume import ResumeExtractionResponse
from app.schemas.skill import (
    SkillExtractionRequest,
    SkillExtractionResponse,
)
from app.services.resume_extractor import ResumeExtractionError
from app.services.resume_pipeline import process_resume
from app.services.skill_extractor import extract_skills

router = APIRouter(prefix="/api/v1/resumes", tags=["Resumes"])


@router.post(
    "/extract",
    response_model=ResumeExtractionResponse,
)
async def extract_resume(file: UploadFile = File(...)):
    allowed_extensions = {".pdf", ".docx"}

    extension = os.path.splitext(file.filename or "")[1].lower()

    if extension not in allowed_extensions:
        raise HTTPException(
            status_code=400,
            detail="Only PDF and DOCX files are supported",
        )

    temp_path = None

    try:
        content = await file.read()

        if not content:
            raise HTTPException(
                status_code=400,
                detail="Uploaded file is empty",
            )

        with tempfile.NamedTemporaryFile(
            delete=False,
            suffix=extension,
        ) as temp_file:
            temp_file.write(content)
            temp_path = temp_file.name

        result = process_resume(temp_path)

        return ResumeExtractionResponse(**result)

    except ResumeExtractionError as error:
        raise HTTPException(
            status_code=422,
            detail=str(error),
        ) from error

    finally:
        if temp_path and os.path.exists(temp_path):
            os.remove(temp_path)

        await file.close()


@router.post(
    "/extract-skills",
    response_model=SkillExtractionResponse,
)
async def extract_resume_skills(
    request: SkillExtractionRequest,
):
    skills = extract_skills(request.text)

    return SkillExtractionResponse(skills=skills)
