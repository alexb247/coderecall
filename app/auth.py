"""Authentication: bcrypt-hashed passwords and JWT bearer tokens.

Passwords are never stored, only their bcrypt hashes. Login issues a signed
token that the frontend sends back in the Authorization header; every
protected route resolves it to a User through the get_current_user dependency.
SECRET_KEY signs the tokens; the dev fallback below is only allowed alongside
the SQLite dev database — on Postgres the app refuses to start without a real
SECRET_KEY, because tokens signed with a public default are forgeable.
"""
import os
from datetime import datetime, timedelta, timezone

import bcrypt
import jwt
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from . import models
from .database import DATABASE_URL, get_db

SECRET_KEY = os.environ.get("SECRET_KEY") or None
if SECRET_KEY is None:
    if DATABASE_URL.startswith("postgresql"):
        raise RuntimeError(
            "SECRET_KEY environment variable is not set. DATABASE_URL points at "
            "Postgres, so this looks like production, and signing tokens with the "
            "built-in dev secret would let anyone forge logins. Set SECRET_KEY "
            "on the host before starting the app."
        )
    SECRET_KEY = "dev-secret-change-me"  # SQLite dev database only
ALGORITHM = "HS256"
TOKEN_TTL_DAYS = 7

bearer = HTTPBearer(auto_error=False)


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()


def verify_password(password: str, password_hash: str) -> bool:
    return bcrypt.checkpw(password.encode(), password_hash.encode())


def create_token(user_id: int) -> str:
    payload = {
        "sub": str(user_id),
        "exp": datetime.now(timezone.utc) + timedelta(days=TOKEN_TTL_DAYS),
    }
    return jwt.encode(payload, SECRET_KEY, algorithm=ALGORITHM)


def get_current_user(
    creds: HTTPAuthorizationCredentials | None = Depends(bearer),
    db: Session = Depends(get_db),
) -> models.User:
    if creds is None:
        raise HTTPException(status_code=401, detail="Not authenticated")
    try:
        payload = jwt.decode(creds.credentials, SECRET_KEY, algorithms=[ALGORITHM])
    except jwt.PyJWTError:
        raise HTTPException(status_code=401, detail="Invalid or expired token")
    user = db.get(models.User, int(payload["sub"]))
    if user is None:
        raise HTTPException(status_code=401, detail="User not found")
    return user
