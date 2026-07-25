"""Create a demo account with realistic sample data.

Run once after setup:  python3 seed.py
Safe to re-run: it wipes and rebuilds only the demo account's data.
"""
from datetime import date, timedelta

from app import models
from app.auth import hash_password
from app.database import Base, SessionLocal, engine, ensure_schema

DEMO_EMAIL = "demo@coderecall.app"
DEMO_PASSWORD = "try-coderecall"

SAMPLE = [
    # name, pattern, ease, interval, reps, days_until_due (negative = overdue)
    ("Group Anagrams", "Arrays & Hashing", 2.5, 3, 2, 0),
    ("Two Sum", "Arrays & Hashing", 2.65, 8, 3, -1),
    ("Valid Parentheses", "Stack", 2.5, 1, 1, 0),
    ("Bucket Sort / Top K Frequent", "Arrays & Hashing", 2.3, 1, 2, 0),
    ("Binary Search", "Binary Search", 2.8, 19, 4, 6),
    ("Reverse Linked List", "Linked List", 2.65, 8, 3, 3),
    ("Product of Array Except Self", "Arrays & Hashing", 2.5, 0, 0, 0),
]


def main() -> None:
    # migrate first: against a database created before the archived column
    # existed, create_all alone leaves the column missing and inserts fail
    ensure_schema()
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        user = db.query(models.User).filter_by(email=DEMO_EMAIL).first()
        if user is None:
            user = models.User(
                email=DEMO_EMAIL, password_hash=hash_password(DEMO_PASSWORD)
            )
            db.add(user)
            db.commit()
            db.refresh(user)

        db.query(models.Problem).filter_by(user_id=user.id).delete()
        db.commit()

        today = date.today()
        for name, pattern, ease, interval, reps, offset in SAMPLE:
            problem = models.Problem(
                user_id=user.id,
                name=name,
                pattern=pattern,
                ease=ease,
                interval_days=interval,
                rep_count=reps,
                next_due=today + timedelta(days=offset),
            )
            db.add(problem)
            db.flush()
            for i in range(reps):
                db.add(
                    models.Rep(
                        problem_id=problem.id, grade=2, interval_after=max(1, interval)
                    )
                )
        db.commit()
        print(f"Demo account ready.\n  email:    {DEMO_EMAIL}\n  password: {DEMO_PASSWORD}")
    finally:
        db.close()


if __name__ == "__main__":
    main()
