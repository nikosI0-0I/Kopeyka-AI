"""Authentication and workspace authorization dependencies."""
import hmac
from fastapi import Depends, Header, HTTPException
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session
from backend.core.security import decode_token, token_hash, unauthorized
from backend.database.connection import get_db
from backend.models.user import User, UserSession

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="auth/token")


def get_current_user(token: str = Depends(oauth2_scheme), db: Session = Depends(get_db)):
    claims = decode_token(token, "access")
    session = db.get(UserSession, claims["sid"])
    if (not session or session.revoked or session.user_id != int(claims["sub"])
            or not hmac.compare_digest(session.access_token_hash, token_hash(token))):
        raise unauthorized()
    user = db.get(User, session.user_id)
    if not user or not user.is_active:
        raise unauthorized()
    return user


def get_scoped_db(db: Session = Depends(get_db), user: User = Depends(get_current_user),
                  x_workspace_user: int | None = Header(default=None)):
    db.info.update(user_id=user.id, is_admin=user.role == "admin")
    if x_workspace_user is not None:
        if user.role != "admin" and x_workspace_user != user.id:
            raise HTTPException(403, "Only administrators can select another workspace.")
        if not db.get(User, x_workspace_user):
            raise HTTPException(404, "Workspace owner not found.")
        db.info["scope_user_id"] = x_workspace_user
    return db


def require_admin(user: User = Depends(get_current_user)):
    if user.role != "admin":
        raise HTTPException(403, "Administrator access required.")
    return user
