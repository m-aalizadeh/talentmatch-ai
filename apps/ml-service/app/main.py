from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.api.resumes import router as resumes_router
from app.services.skill_extractor import SkillExtractor


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Load the ML model once and reuse it for the lifetime of the API process."""
    skill_extractor = SkillExtractor()
    skill_extractor.load_model()
    app.state.skill_extractor = skill_extractor

    try:
        yield
    finally:
        app.state.skill_extractor = None


app = FastAPI(
    title="TalentMatch AI",
    description="Machine Learning Service",
    version="0.1.0",
    lifespan=lifespan,
)

app.include_router(resumes_router)


@app.get("/health")
def health_check():
    return {"status": "healthy", "service": "ml-service"}


@app.get("/")
def root():
    return {"message": "Welcome to TalentMatch AI ML Service"}
