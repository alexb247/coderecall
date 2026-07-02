from datetime import date, datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .. import models, schemas
from ..auth import get_current_user
from ..database import get_db
from ..scheduler import schedule

router = APIRouter(tags=["problems"])


@router.get("/problems", response_model=list[schemas.ProblemOut])
def list_problems(
    user: models.User = Depends(get_current_user), db: Session = Depends(get_db)
):
    return db.scalars(
        select(models.Problem)
        .where(models.Problem.user_id == user.id)
        .order_by(models.Problem.next_due, models.Problem.id)
    ).all()


@router.post("/problems", response_model=schemas.ProblemOut, status_code=201)
def create_problem(
    body: schemas.ProblemIn,
    user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    problem = models.Problem(user_id=user.id, **body.model_dump())
    db.add(problem)
    db.commit()
    db.refresh(problem)
    return problem


@router.get("/queue", response_model=list[schemas.ProblemOut])
def due_queue(
    user: models.User = Depends(get_current_user), db: Session = Depends(get_db)
):
    """Everything due today or overdue, oldest debt first. New problems are due
    immediately, so adding one puts it straight into today's queue."""
    return db.scalars(
        select(models.Problem)
        .where(models.Problem.user_id == user.id, models.Problem.next_due <= date.today())
        .order_by(models.Problem.next_due, models.Problem.id)
    ).all()


@router.post("/problems/{problem_id}/reps", response_model=schemas.ProblemOut)
def log_rep(
    problem_id: int,
    body: schemas.RepIn,
    user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    problem = db.get(models.Problem, problem_id)
    if problem is None or problem.user_id != user.id:
        raise HTTPException(status_code=404, detail="Problem not found")

    problem.ease, problem.interval_days = schedule(
        problem.ease, problem.interval_days, body.grade
    )
    problem.rep_count += 1
    problem.next_due = date.today() + timedelta(days=problem.interval_days)

    db.add(
        models.Rep(
            problem_id=problem.id,
            grade=body.grade,
            interval_after=problem.interval_days,
        )
    )
    db.commit()
    db.refresh(problem)
    return problem


@router.get("/stats", response_model=schemas.StatsOut)
def stats(user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    today = date.today()
    week_ago = datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(days=7)

    problems = db.scalar(
        select(func.count())
        .select_from(models.Problem)
        .where(models.Problem.user_id == user.id)
    )
    due_today = db.scalar(
        select(func.count())
        .select_from(models.Problem)
        .where(models.Problem.user_id == user.id, models.Problem.next_due <= today)
    )
    total_reps = db.scalar(
        select(func.count())
        .select_from(models.Rep)
        .join(models.Problem)
        .where(models.Problem.user_id == user.id)
    )
    reps_last_7 = db.scalar(
        select(func.count())
        .select_from(models.Rep)
        .join(models.Problem)
        .where(models.Problem.user_id == user.id, models.Rep.created_at >= week_ago)
    )
    return {
        "problems": problems,
        "due_today": due_today,
        "total_reps": total_reps,
        "reps_last_7_days": reps_last_7,
    }
