"""Database tables. Three of them, and the relationships tell the story:
a User owns Problems, and each Problem accumulates a history of Reps.

Scheduling state (ease, interval_days, next_due) lives on the Problem so the
due queue is a single indexed query. The Rep table is the append-only history,
which is what stats and streaks are computed from.
"""
from datetime import date, datetime, timezone

from sqlalchemy import ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .database import Base


def utcnow() -> datetime:
    """Naive UTC timestamp, kept consistent across the whole app."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    created_at: Mapped[datetime] = mapped_column(default=utcnow)

    problems = relationship("Problem", back_populates="owner", cascade="all, delete-orphan")


class Problem(Base):
    __tablename__ = "problems"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    name: Mapped[str] = mapped_column(String(255))
    url: Mapped[str] = mapped_column(String(500), default="")
    pattern: Mapped[str] = mapped_column(String(100), default="")
    notes: Mapped[str] = mapped_column(Text, default="")

    # scheduling state, updated by app.scheduler after every rep
    ease: Mapped[float] = mapped_column(default=2.5)
    interval_days: Mapped[int] = mapped_column(default=0)
    rep_count: Mapped[int] = mapped_column(default=0)
    next_due: Mapped[date] = mapped_column(default=date.today, index=True)

    # archived problems leave the queue and stats but keep their rep history,
    # so retiring a problem is reversible
    archived: Mapped[bool] = mapped_column(default=False)

    created_at: Mapped[datetime] = mapped_column(default=utcnow)

    owner = relationship("User", back_populates="problems")
    reps = relationship("Rep", back_populates="problem", cascade="all, delete-orphan")


class Rep(Base):
    __tablename__ = "reps"

    id: Mapped[int] = mapped_column(primary_key=True)
    problem_id: Mapped[int] = mapped_column(ForeignKey("problems.id"), index=True)
    grade: Mapped[int] = mapped_column()          # 0 fail, 1 hard, 2 good, 3 easy
    interval_after: Mapped[int] = mapped_column() # what the scheduler decided
    created_at: Mapped[datetime] = mapped_column(default=utcnow)

    problem = relationship("Problem", back_populates="reps")
