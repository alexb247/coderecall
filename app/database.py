"""Database engine and session setup.

DATABASE_URL controls where data lives. It defaults to a local SQLite file for
development; in production it points at Postgres (set as an environment
variable on the host, never committed).
"""
import os

from sqlalchemy import create_engine, inspect, text
from sqlalchemy.orm import DeclarativeBase, sessionmaker

DATABASE_URL = os.environ.get("DATABASE_URL", "sqlite:///./tracker.db")

# Hosts (Render, Neon, Heroku) hand out postgres:// or postgresql:// URLs, but
# SQLAlchemy needs the driver spelled out to pick psycopg 3 over psycopg2.
if DATABASE_URL.startswith("postgres://"):
    DATABASE_URL = DATABASE_URL.replace("postgres://", "postgresql+psycopg://", 1)
elif DATABASE_URL.startswith("postgresql://"):
    DATABASE_URL = DATABASE_URL.replace("postgresql://", "postgresql+psycopg://", 1)

if DATABASE_URL.startswith("sqlite"):
    # SQLite needs this flag because FastAPI may touch the connection from
    # different threads. Postgres does not use it.
    engine_kwargs = {"connect_args": {"check_same_thread": False}}
else:
    # Serverless Postgres (Neon) drops idle connections when it autosuspends;
    # pre-ping replaces dead pooled connections instead of erroring on them.
    engine_kwargs = {"pool_pre_ping": True}

engine = create_engine(DATABASE_URL, **engine_kwargs)
SessionLocal = sessionmaker(bind=engine, autocommit=False, autoflush=False)


class Base(DeclarativeBase):
    pass


def get_db():
    """FastAPI dependency: one database session per request, always closed."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def ensure_schema() -> None:
    """Apply the tiny migrations this project needs. create_all only creates
    missing tables, so columns added after a database already exists have to
    be bolted on here."""
    inspector = inspect(engine)
    if not inspector.has_table("problems"):
        return  # fresh database, create_all will build everything current
    columns = {c["name"] for c in inspector.get_columns("problems")}
    if "archived" not in columns:
        with engine.begin() as conn:
            conn.execute(
                text("ALTER TABLE problems ADD COLUMN archived BOOLEAN NOT NULL DEFAULT FALSE")
            )
