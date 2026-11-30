from fastapi import FastAPI

from app.api.resumes import router as resumes_router

app = FastAPI(
    title="TalentMatch AI",
    description="Machine Learning Service",
    version="0.1.0",
)

app.include_router(resumes_router)


@app.get("/health")
def health_check():
    return {"status": "healthy", "service": "ml-service"}


@app.get("/")
def root():
    return {"message": "Welcome to TalentMatch AI ML Service"}
