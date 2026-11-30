"""Administrative account management."""
from fastapi import HTTPException
from sqlalchemy import update
from backend.models.user import User, UserSession


def update_user(db, actor, user_id, payload):
    user = db.get(User, user_id)
    if not user:
        raise HTTPException(404, "User not found.")
    changes = payload.model_dump(exclude_unset=True, exclude_none=True)
    if user.id == actor.id and (changes.get("is_active") is False or changes.get("role", "admin") != "admin"):
        raise HTTPException(400, "You cannot disable or demote your own administrator account.")
    for key, value in changes.items():
        setattr(user, key, value)
    if "role" in changes or changes.get("is_active") is False:
        db.execute(update(UserSession).where(UserSession.user_id == user_id).values(revoked=True))
    db.commit()
    db.refresh(user)
    return user
