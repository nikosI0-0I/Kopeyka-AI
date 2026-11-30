"""bcrypt passwords and typed, validated JWTs."""
import hashlib
from datetime import datetime, timedelta, timezone
import uuid
import bcrypt
import jwt
from fastapi import HTTPException
from backend.core.config import settings


def hash_password(password):
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt(rounds=12)).decode()


def verify_password(password, hashed):
    try:
        return bcrypt.checkpw(password.encode(), hashed.encode())
    except (ValueError, TypeError):
        return False


def token_hash(token):
    return hashlib.sha256(token.encode()).hexdigest()


def unauthorized():
    return HTTPException(401, "Invalid or expired credentials.", headers={"WWW-Authenticate": "Bearer"})


def encode_token(user_id, session_id, kind, duration):
    now = datetime.now(timezone.utc)
    return jwt.encode({
        "sub": str(user_id), "sid": session_id, "type": kind,
        "jti": str(uuid.uuid4()), "iat": now, "exp": now + duration,
        "iss": "kopeyka-ai", "aud": "kopeyka-web",
    }, settings.JWT_SECRET, algorithm="HS256")


def decode_token(token, kind):
    try:
        claims = jwt.decode(token, settings.JWT_SECRET, algorithms=["HS256"],
                            issuer="kopeyka-ai", audience="kopeyka-web",
                            options={"require": ["sub", "sid", "type", "jti", "iat", "exp"]})
        if claims["type"] != kind or not str(claims["sub"]).isdigit():
            raise unauthorized()
        return claims
    except jwt.InvalidTokenError:
        raise unauthorized()


def make_pair(user_id, session_id):
    return {
        "access_token": encode_token(user_id, session_id, "access", timedelta(minutes=settings.ACCESS_TOKEN_MINUTES)),
        "refresh_token": encode_token(user_id, session_id, "refresh", timedelta(days=settings.REFRESH_TOKEN_DAYS)),
        "token_type": "bearer", "expires_in": settings.ACCESS_TOKEN_MINUTES * 60,
    }
