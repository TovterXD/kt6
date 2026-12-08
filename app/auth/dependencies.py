from typing import Annotated

import jwt
from fastapi import Depends, HTTPException
from fastapi.security import OAuth2PasswordBearer

from app.auth.service import token_user_id
from app.db import DbSession
from app.models import Role, User

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/login")


def credentials_error() -> HTTPException:
    return HTTPException(401, "Неверные данные для входа или истёк срок сессии.", headers={"WWW-Authenticate": "Bearer"})


def current_user(db: DbSession, token: Annotated[str, Depends(oauth2_scheme)]) -> User:
    try:
        user_id = token_user_id(token)
    except (jwt.InvalidTokenError, ValueError) as exc:
        raise credentials_error() from exc
    user = db.get(User, user_id)
    if user is None:
        raise credentials_error()
    return user


CurrentUser = Annotated[User, Depends(current_user)]


def require_admin(user: CurrentUser) -> User:
    if user.role != Role.ADMIN:
        raise HTTPException(403, "Требуется роль администратора.")
    return user


AdminUser = Annotated[User, Depends(require_admin)]
