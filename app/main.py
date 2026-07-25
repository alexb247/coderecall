"""Application entry point. Run locally with:

    uvicorn app.main:app --reload

Interactive API docs are served automatically at /docs.
"""
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse

from .database import Base, engine, ensure_schema
from .routers import auth as auth_routes
from .routers import problems as problem_routes

ensure_schema()
Base.metadata.create_all(bind=engine)

app = FastAPI(title="CodeRecall", version="0.1.0")
app.include_router(auth_routes.router)
app.include_router(problem_routes.router)

STATIC_DIR = Path(__file__).resolve().parent.parent / "static"


@app.get("/", include_in_schema=False)
def index():
    return FileResponse(STATIC_DIR / "index.html")
