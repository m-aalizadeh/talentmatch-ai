from pydantic import BaseModel, Field


class SkillExtractionRequest(BaseModel):
    text: str = Field(min_length=1, description="Resume text for skill extraction")


class ExtractedSkill(BaseModel):
    name: str = Field(description="Canonical skill name")
    category: str = Field(description="Skill category")


class SkillExtractionResponse(BaseModel):
    skills: list[ExtractedSkill]
