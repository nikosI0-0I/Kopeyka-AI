"""Account lifecycle and atomic refresh-token rotation."""
from datetime import datetime, timedelta, timezone
import hmac
import uuid
from fastapi import HTTPException
from sqlalchemy import update
from sqlalchemy.exc import IntegrityError
from backend.core.config import settings
from backend.core.security import hash_password, verify_password, token_hash, decode_token, make_pair, unauthorized
from backend.database.seed import seed_categories
from backend.models.user import User, UserSession

# Equal-cost password check for unknown emails to reduce account timing leakage.
DUMMY_HASH = hash_password("not-a-real-account-password")


class AuthService:
    @staticmethod
    def register(db, payload):
        user = User(email=str(payload.email).lower(), full_name=payload.full_name,
                    hashed_password=hash_password(payload.password), role="user", is_active=True)
        db.add(user)
        try:
            db.flush()
            db.info.update(user_id=user.id, is_admin=False)
            seed_categories(db, user.id, commit=False)
            db.commit()
            db.refresh(user)
        except IntegrityError:
            db.rollback()
            raise HTTPException(409, "An account with this email already exists.")
        return user

    @staticmethod
    def login(db, email, password):
        user = db.query(User).filter(User.email == str(email).strip().lower()).first()
        valid = verify_password(password, user.hashed_password if user else DUMMY_HASH)
        if not user or not valid or not user.is_active:
            raise unauthorized()
        sid = str(uuid.uuid4())
        pair = make_pair(user.id, sid)
        db.add(UserSession(id=sid, user_id=user.id,
                           access_token_hash=token_hash(pair["access_token"]),
                           refresh_token_hash=token_hash(pair["refresh_token"]),
                           expires_at=datetime.now(timezone.utc) + timedelta(days=settings.REFRESH_TOKEN_DAYS)))
        db.commit()
        return pair

    @staticmethod
    def refresh(db, token):
        claims = decode_token(token, "refresh")
        user = db.get(User, int(claims["sub"]))
        if not user or not user.is_active:
            raise unauthorized()
        pair = make_pair(user.id, claims["sid"])
        # Compare-and-swap ensures only one concurrent refresh can succeed.
        result = db.execute(update(UserSession).where(
            UserSession.id == claims["sid"], UserSession.user_id == user.id,
            UserSession.revoked.is_(False), UserSession.refresh_token_hash == token_hash(token),
            UserSession.expires_at > datetime.now(timezone.utc),
        ).values(access_token_hash=token_hash(pair["access_token"]),
                 refresh_token_hash=token_hash(pair["refresh_token"]),
                 expires_at=datetime.now(timezone.utc) + timedelta(days=settings.REFRESH_TOKEN_DAYS)))
        if result.rowcount != 1:
            db.rollback()
            raise unauthorized()
        db.commit()
        return pair

    @staticmethod
    def logout(db, token, kind):
        claims = decode_token(token, kind)
        session = db.get(UserSession, claims["sid"])
        digest = session.refresh_token_hash if session and kind == "refresh" else (
            session.access_token_hash if session else "")
        if (not session or session.user_id != int(claims["sub"])
                or not hmac.compare_digest(digest, token_hash(token))):
            raise unauthorized()
        session.revoked = True
        db.commit()
