"""Public authentication endpoints and OAuth2 Swagger compatibility."""
from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import OAuth2PasswordRequestForm, HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session
from backend.database.connection import get_db
from backend.schemas.auth import RegisterRequest, LoginRequest, RefreshRequest, TokenResponse, UserResponse
from backend.services.auth_service import AuthService

router = APIRouter(prefix="/auth", tags=["Authentication"])
optional_bearer = HTTPBearer(auto_error=False)


@router.post("/register", response_model=UserResponse, status_code=201)
def register(payload: RegisterRequest, db: Session = Depends(get_db)):
    return AuthService.register(db, payload)


@router.post("/login", response_model=TokenResponse)
def login(payload: LoginRequest, db: Session = Depends(get_db)):
    return AuthService.login(db, payload.email, payload.password)


@router.post("/token", response_model=TokenResponse, include_in_schema=False)
def swagger_token(form: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)):
    return AuthService.login(db, form.username, form.password)


@router.post("/refresh", response_model=TokenResponse)
def refresh(payload: RefreshRequest, db: Session = Depends(get_db)):
    return AuthService.refresh(db, payload.refresh_token)


@router.post("/logout", status_code=204)
def logout(payload: RefreshRequest | None = None,
           bearer: HTTPAuthorizationCredentials | None = Depends(optional_bearer),
           db: Session = Depends(get_db)):
    if payload:
        AuthService.logout(db, payload.refresh_token, "refresh")
    elif bearer:
        AuthService.logout(db, bearer.credentials, "access")
    else:
        raise HTTPException(401, "A token is required.")
