
from fastapi import FastAPI

app = FastAPI(
    title="Evidence-Grounded AI Research Assistant",
    description=(
        "An AI research assistant that generates "
        "evidence-backed answers with citation verification."
    ),
    version="1.0.0"
)


@app.get("/")
def root():
    return {
        "message": "Evidence-Grounded AI Research Assistant API is running.",
        "status": "healthy"
    }
