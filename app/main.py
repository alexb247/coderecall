"""Application entry point. Run locally with:

    uvicorn app.main:app --reload

In production, run `python -m app.main`, which binds to the PORT the host
assigns (Render sets it as an environment variable). Interactive API docs are
served automatically at /docs.
"""
import os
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


# HEAD is included because uptime monitors and load-balancer health checks
# probe with it; FastAPI does not add it to GET routes automatically.
@app.api_route("/", methods=["GET", "HEAD"], include_in_schema=False)
def index():
    return FileResponse(STATIC_DIR / "index.html")


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("app.main:app", host="0.0.0.0", port=int(os.environ.get("PORT", "8000")))
