from typing import Literal

from pydantic import BaseModel, Field


class SkillExtractionRequest(BaseModel):
    cleaned_text: str = Field(
        min_length=1, description="Resume text for skill extraction"
    )


class SkillEvidence(BaseModel):
    matched_text: str = Field(description="Exact matched phrase from the resume")
    context: str = Field(description="Sentence containing the matched phrase")
    section: str = Field(description="Resume section containing this evidence")
    start: int = Field(ge=0, description="Start character offset in cleaned_text")
    end: int = Field(gt=0, description="End character offset in cleaned_text")
    sources: list[Literal["taxonomy_matcher", "gliner"]] = Field(
        description="Detection sources supporting this evidence"
    )
    model_score: float | None = Field(
        default=None,
        ge=0.0,
        le=1.0,
        description="GLiNER score; null for deterministic taxonomy matches",
    )


class ExtractedSkill(BaseModel):
    name: str = Field(description="Canonical skill name")
    category: str = Field(description="Canonical taxonomy category")
    entity_type: str = Field(description="Broad entity type derived from category")
    evidence: list[SkillEvidence] = Field(default_factory=list)
    sections: list[str] = Field(default_factory=list)
    sources: list[Literal["taxonomy_matcher", "gliner"]] = Field(default_factory=list)


class SkillExtractionResponse(BaseModel):
    skills: list[ExtractedSkill]
