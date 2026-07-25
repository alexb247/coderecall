from datetime import date, datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import case, func, select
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
        .order_by(models.Problem.archived, models.Problem.next_due, models.Problem.id)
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
        .where(
            models.Problem.user_id == user.id,
            models.Problem.next_due <= date.today(),
            models.Problem.archived.is_(False),
        )
        .order_by(models.Problem.next_due, models.Problem.id)
    ).all()


@router.patch("/problems/{problem_id}", response_model=schemas.ProblemOut)
def update_problem(
    problem_id: int,
    body: schemas.ProblemPatch,
    user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Edit a problem's details, or archive/restore it. Archiving hides the
    problem from the queue and stats without deleting its rep history."""
    problem = db.get(models.Problem, problem_id)
    if problem is None or problem.user_id != user.id:
        raise HTTPException(status_code=404, detail="Problem not found")
    # exclude_none: None only ever means "field not sent" — every real value
    # is non-null (clearing url/pattern/notes is done with an empty string)
    for field, value in body.model_dump(exclude_unset=True, exclude_none=True).items():
        setattr(problem, field, value)
    db.commit()
    db.refresh(problem)
    return problem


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

    # archived problems (and their reps) are invisible to stats; the rows come
    # back if the problem is restored
    active = (
        models.Problem.user_id == user.id,
        models.Problem.archived.is_(False),
    )
    problems = db.scalar(
        select(func.count()).select_from(models.Problem).where(*active)
    )
    due_today = db.scalar(
        select(func.count())
        .select_from(models.Problem)
        .where(*active, models.Problem.next_due <= today)
    )
    total_reps = db.scalar(
        select(func.count()).select_from(models.Rep).join(models.Problem).where(*active)
    )
    reps_last_7 = db.scalar(
        select(func.count())
        .select_from(models.Rep)
        .join(models.Problem)
        .where(*active, models.Rep.created_at >= week_ago)
    )
    return {
        "problems": problems,
        "due_today": due_today,
        "total_reps": total_reps,
        "reps_last_7_days": reps_last_7,
    }


@router.get("/stats/patterns", response_model=list[schemas.PatternStatsOut])
def stats_by_pattern(
    user: models.User = Depends(get_current_user), db: Session = Depends(get_db)
):
    """Per-pattern breakdown: where the problems are, where the reps go, and
    where the failures cluster — the signal for which sections to drill."""
    today = date.today()

    problem_rows = db.execute(
        select(
            models.Problem.pattern,
            func.count().label("problems"),
            func.sum(case((models.Problem.next_due <= today, 1), else_=0)).label(
                "due_today"
            ),
        )
        .where(models.Problem.user_id == user.id, models.Problem.archived.is_(False))
        .group_by(models.Problem.pattern)
        .order_by(models.Problem.pattern)
    ).all()

    rep_rows = db.execute(
        select(
            models.Problem.pattern,
            func.count().label("total_reps"),
            func.sum(case((models.Rep.grade == 0, 1), else_=0)).label("failed_reps"),
        )
        .select_from(models.Rep)
        .join(models.Problem)
        .where(models.Problem.user_id == user.id, models.Problem.archived.is_(False))
        .group_by(models.Problem.pattern)
    ).all()
    reps = {row.pattern: row for row in rep_rows}

    return [
        {
            "pattern": row.pattern,
            "problems": row.problems,
            "total_reps": reps[row.pattern].total_reps if row.pattern in reps else 0,
            "failed_reps": reps[row.pattern].failed_reps if row.pattern in reps else 0,
            "due_today": row.due_today,
        }
        for row in problem_rows
    ]
