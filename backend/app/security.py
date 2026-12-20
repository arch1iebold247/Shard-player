import hashlib
import os
from datetime import datetime, timedelta, timezone

import jwt
from pwdlib import PasswordHash

password_hash = PasswordHash.recommended()
JWT_SECRET = os.getenv("SHARD_JWT_SECRET", "")
JWT_ALGORITHM = "HS256"


def hash_password(password: str) -> str:
    return password_hash.hash(password)


def verify_password(password: str, hashed: str) -> bool:
    return password_hash.verify(password, hashed)


def hash_code(code: str) -> str:
    return hashlib.sha256(code.encode("utf-8")).hexdigest()


def issue_token(subject: str, scope: str, expires_minutes: int, **claims: str) -> str:
    if len(JWT_SECRET) < 32:
        raise RuntimeError("SHARD_JWT_SECRET must contain at least 32 characters")
    now = datetime.now(timezone.utc)
    payload = {
        "sub": subject,
        "scope": scope,
        "iat": now,
        "exp": now + timedelta(minutes=expires_minutes),
        **claims,
    }
    return jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALGORITHM)


def decode_token(token: str) -> dict:
    if len(JWT_SECRET) < 32:
        raise RuntimeError("SHARD_JWT_SECRET must contain at least 32 characters")
    return jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGORITHM])
