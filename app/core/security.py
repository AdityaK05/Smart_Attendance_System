"""
Authentication, password hashing, PyJWT tokens, and refresh/CSRF helpers.
"""
import hashlib
import re
import secrets
import string
from datetime import datetime, timedelta, timezone
from typing import Any, Optional, Tuple, Union

import bcrypt
import jwt

from app.core.config import settings

COMMON_WEAK_PASSWORDS = {
    "password", "password1", "password123", "12345678", "123456789", "1234567890",
    "qwerty123", "admin123", "admin@123", "welcome123", "letmein123", "smartattend",
}


def verify_password(plain_password: str, hashed_password: str) -> bool:
    if not plain_password or not hashed_password:
        return False
    try:
        return bcrypt.checkpw(
            plain_password.encode("utf-8"),
            hashed_password.encode("utf-8"),
        )
    except (ValueError, TypeError):
        return False


def get_password_hash(password: str) -> str:
    salt = bcrypt.gensalt(rounds=12)
    return bcrypt.hashpw(password.encode("utf-8"), salt).decode("utf-8")


def create_access_token(
    subject: Union[str, Any],
    role: str,
    department_id: Optional[int] = None,
    token_version: int = 0,
    expires_delta: Optional[timedelta] = None,
) -> str:
    now = datetime.now(timezone.utc)
    expire = now + (expires_delta or timedelta(minutes=settings.JWT_EXPIRATION_MINUTES))

    to_encode: dict[str, Any] = {
        "exp": expire,
        "iat": now,
        "sub": str(subject),
        "role": role,
        "ver": token_version,
        "typ": "access",
    }
    if department_id is not None:
        to_encode["dept"] = department_id

    return jwt.encode(to_encode, settings.JWT_SECRET_KEY, algorithm=settings.JWT_ALGORITHM)


def decode_access_token(token: str) -> dict[str, Any]:
    return jwt.decode(
        token,
        settings.JWT_SECRET_KEY,
        algorithms=[settings.JWT_ALGORITHM],
        options={"require": ["exp", "sub"]},
    )


def generate_temporary_password(length: int = 16) -> str:
    """Generate a cryptographically secure temporary password meeting policy."""
    specials = "!@#$%^&*-_"
    alphabet = string.ascii_letters + string.digits + specials
    while True:
        password = "".join(secrets.choice(alphabet) for _ in range(max(length, 12)))
        if is_valid_password_policy(password):
            return password


def validate_password_policy(password: str) -> Tuple[bool, str]:
    """
    Strong password policy:
    - At least 10 characters (max 128)
    - At least one uppercase letter, one lowercase letter, one digit, one symbol
    - Not a common weak password
    """
    if not password or not password.strip():
        return False, "Password cannot be empty."
    if len(password) < 10:
        return False, "Password must be at least 10 characters long."
    if len(password) > 128:
        return False, "Password must be 128 characters or fewer."
    if password.lower() in COMMON_WEAK_PASSWORDS:
        return False, "Password is too common. Choose a less predictable password."
    if not re.search(r"[a-z]", password):
        return False, "Password must include at least one lowercase letter."
    if not re.search(r"[A-Z]", password):
        return False, "Password must include at least one uppercase letter."
    if not re.search(r"\d", password):
        return False, "Password must include at least one number."
    if not re.search(r"[^A-Za-z0-9\s]", password):
        return False, "Password must include at least one special character."
    return True, ""


def is_valid_password_policy(password: str) -> bool:
    ok, _ = validate_password_policy(password)
    return ok


def generate_reset_token() -> Tuple[str, str]:
    """Generate a secure URL-safe reset token and its SHA-256 hash."""
    token = secrets.token_urlsafe(32)
    return token, hash_token(token)


def hash_reset_token(token: str) -> str:
    return hash_token(token)


def generate_refresh_token() -> Tuple[str, str]:
    """Generate a cryptographically random refresh token and its SHA-256 hash."""
    token = secrets.token_urlsafe(48)
    return token, hash_token(token)


def generate_csrf_token() -> str:
    return secrets.token_urlsafe(32)


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()
