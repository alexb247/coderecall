"""Request and response shapes. Pydantic validates every request body before
route code runs, so bad input is rejected at the door with a clear 422."""
from datetime import date

from pydantic import BaseModel, ConfigDict, Field


class Credentials(BaseModel):
    email: str = Field(min_length=3, max_length=255)
    password: str = Field(min_length=8, max_length=128)


class TokenOut(BaseModel):
    token: str
    email: str


class ProblemIn(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    url: str = Field(default="", max_length=500)
    pattern: str = Field(default="", max_length=100)
    notes: str = Field(default="", max_length=5000)


class ProblemPatch(BaseModel):
    """Partial update: only the fields present in the request are applied."""

    name: str | None = Field(default=None, min_length=1, max_length=255)
    url: str | None = Field(default=None, max_length=500)
    pattern: str | None = Field(default=None, max_length=100)
    notes: str | None = Field(default=None, max_length=5000)
    archived: bool | None = None


class ProblemOut(ProblemIn):
    model_config = ConfigDict(from_attributes=True)

    id: int
    ease: float
    interval_days: int
    rep_count: int
    next_due: date
    archived: bool


class RepIn(BaseModel):
    grade: int = Field(ge=0, le=3, description="0 fail, 1 hard, 2 good, 3 easy")


class StatsOut(BaseModel):
    problems: int
    due_today: int
    total_reps: int
    reps_last_7_days: int


class PatternStatsOut(BaseModel):
    pattern: str
    problems: int
    total_reps: int
    failed_reps: int
    due_today: int
