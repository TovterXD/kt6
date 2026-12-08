from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.security import OAuth2PasswordRequestForm

from app.auth.dependencies import CurrentUser, credentials_error
from app.auth.rate_limit import enforce_login_limit
from app.auth.schemas import RegisterRequest, TokenResponse, UserResponse
from app.auth.service import EmailInUse, authenticate, create_user, issue_token
from app.db import DbSession

router = APIRouter(prefix="/auth", tags=["Аккаунт"])


@router.post("/register", response_model=UserResponse, status_code=201)
def register(data: RegisterRequest, db: DbSession):
    try:
        return create_user(db, data)
    except EmailInUse as exc:
        raise HTTPException(409, "Аккаунт с таким email уже существует.") from exc


@router.post("/login", response_model=TokenResponse)
def login(
    request: Request,
    response: Response,
    form: Annotated[OAuth2PasswordRequestForm, Depends()],
    db: DbSession,
):
    email = form.username.strip().casefold()
    enforce_login_limit(request, email)
    if len(email) > 254 or not 1 <= len(form.password) <= 128:
        raise credentials_error()
    user = authenticate(db, email, form.password)
    if user is None:
        raise credentials_error()
    response.headers["Cache-Control"] = "no-store"
    response.headers["Pragma"] = "no-cache"
    return TokenResponse(access_token=issue_token(user))


@router.get("/me", response_model=UserResponse)
def me(user: CurrentUser):
    return user
