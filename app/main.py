from fastapi import FastAPI
from app.api.routes import router
from app.auth.routes import auth_router
from app.db.database import init_db

app = FastAPI(
    title="Evidence-Grounded AI Research Assistant",
    description=(
        "An AI research assistant that generates "
        "evidence-backed answers with citation verification."
    ),
    version="1.0.0"
)
init_db()
app.include_router(router)
app.include_router(auth_router)


@app.get("/")
def root():
    return {
        "message": "Evidence-Grounded AI Research Assistant API is running.",
        "status": "healthy"
    }
