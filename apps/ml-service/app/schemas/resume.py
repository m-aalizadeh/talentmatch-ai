from pydantic import BaseModel, Field


class ResumeExtractionResponse(BaseModel):
    raw_text: str = Field(description="Original extracted text from the resume")

    cleaned_text: str = Field(description="Normalized and cleaned resume text")

    character_count: int = Field(description="Number of characters in the cleaned text")
