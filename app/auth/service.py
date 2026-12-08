from datetime import UTC, datetime, timedelta
from uuid import UUID

import jwt
from pwdlib import PasswordHash
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.auth.schemas import RegisterRequest
from app.config import settings
from app.models import Role, User

password_hasher = PasswordHash.recommended()
DUMMY_HASH = password_hasher.hash("this password is never used for an account")
JWT_ALGORITHM = "HS256"


class EmailInUse(Exception):
    pass


def create_user(db: Session, data: RegisterRequest, *, role: Role = Role.USER) -> User:
    user = User(
        name=data.name,
        email=str(data.email).casefold(),
        password_hash=password_hasher.hash(data.password.get_secret_value()),
        role=role,
    )
    db.add(user)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        if getattr(exc.orig, "sqlstate", None) == "23505":
            raise EmailInUse from exc
        raise
    return user


def authenticate(db: Session, email: str, password: str) -> User | None:
    user = db.scalar(select(User).where(User.email == email))
    stored_hash = user.password_hash if user else DUMMY_HASH
    return user if password_hasher.verify(password, stored_hash) else None


def issue_token(user: User) -> str:
    now = datetime.now(UTC)
    return jwt.encode(
        {
            "sub": str(user.id),
            "iat": now,
            "exp": now + timedelta(minutes=settings.access_token_minutes),
            "iss": "helpdesk",
        },
        settings.jwt_secret.get_secret_value(),
        algorithm=JWT_ALGORITHM,
    )


def token_user_id(token: str) -> UUID:
    claims = jwt.decode(
        token,
        settings.jwt_secret.get_secret_value(),
        algorithms=[JWT_ALGORITHM],
        issuer="helpdesk",
        options={"require": ["sub", "iat", "exp", "iss"]},
    )
    return UUID(claims["sub"])
