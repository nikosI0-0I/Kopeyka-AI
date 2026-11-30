"""Profile and administrator user directory."""
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session
from backend.core.dependencies import get_current_user, require_admin
from backend.database.connection import get_db
from backend.models.user import User
from backend.schemas.auth import UserResponse, UserUpdate
from backend.services.user_service import update_user

router = APIRouter(tags=["Users"])


@router.get("/users/me", response_model=UserResponse)
def me(user: User = Depends(get_current_user)):
    return user


@router.get("/admin/users", response_model=list[UserResponse])
def users(skip: int = Query(0, ge=0), limit: int = Query(100, ge=1, le=200),
          admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    return db.query(User).order_by(User.id).offset(skip).limit(limit).all()


@router.patch("/admin/users/{user_id}", response_model=UserResponse)
def edit_user(user_id: int, payload: UserUpdate, admin: User = Depends(require_admin),
              db: Session = Depends(get_db)):
    return update_user(db, admin, user_id, payload)
