import uuid
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy.orm import Session, joinedload

from app.core.config import settings
from app.core.database import get_db
from app.core.deps import get_current_user
from app.core.rate_limit import RateLimiter
from app.core.security import (
    create_access_token,
    generate_csrf_token,
    generate_refresh_token,
    generate_reset_token,
    get_password_hash,
    hash_reset_token,
    hash_token,
    validate_password_policy,
    verify_password,
)
from app.models.password_reset import PasswordResetToken
from app.models.refresh_token import RefreshToken
from app.models.user import User
from app.schemas.auth import (
    ChangePasswordRequest,
    FirstTimeSignupRequest,
    ForgotPasswordRequest,
    LoginRequest,
    LoginResponse,
    RefreshResponse,
    ResetPasswordRequest,
    UserMeResponse,
)
from app.services.email_service import send_password_reset_email

login_limiter = RateLimiter(max_requests=5, window_seconds=60, namespace="login")
forgot_password_limiter = RateLimiter(max_requests=3, window_seconds=600, namespace="forgot")
reset_password_limiter = RateLimiter(max_requests=5, window_seconds=300, namespace="reset")
refresh_limiter = RateLimiter(max_requests=30, window_seconds=60, namespace="refresh")

REFRESH_COOKIE_NAME = "refresh_token"
CSRF_COOKIE_NAME = "csrf_token"

router = APIRouter(prefix="/auth", tags=["auth"])


def _set_auth_cookies(response: Response, refresh_token: str, csrf_token: str) -> None:
    max_age = settings.REFRESH_TOKEN_EXPIRE_DAYS * 24 * 60 * 60
    domain = settings.COOKIE_DOMAIN or None
    response.set_cookie(
        key=REFRESH_COOKIE_NAME,
        value=refresh_token,
        httponly=True,
        secure=settings.COOKIE_SECURE,
        samesite=settings.COOKIE_SAMESITE,
        max_age=max_age,
        path="/auth",
        domain=domain,
    )
    response.set_cookie(
        key=CSRF_COOKIE_NAME,
        value=csrf_token,
        httponly=False,
        secure=settings.COOKIE_SECURE,
        samesite=settings.COOKIE_SAMESITE,
        max_age=max_age,
        path="/",
        domain=domain,
    )


def _clear_auth_cookies(response: Response) -> None:
    domain = settings.COOKIE_DOMAIN or None
    response.delete_cookie(key=REFRESH_COOKIE_NAME, path="/auth", domain=domain)
    response.delete_cookie(key=CSRF_COOKIE_NAME, path="/", domain=domain)


def _issue_refresh_token(db: Session, user_id: int, family_id: str | None = None) -> tuple[str, RefreshToken]:
    raw_token, token_hash = generate_refresh_token()
    expires_at = datetime.now(timezone.utc) + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS)
    rec = RefreshToken(
        user_id=user_id,
        token_hash=token_hash,
        family_id=family_id or uuid.uuid4().hex,
        expires_at=expires_at,
    )
    db.add(rec)
    db.flush()
    return raw_token, rec


def revoke_all_user_sessions(db: Session, user: User) -> None:
    """Revokes all refresh tokens and increments token_version to invalidate active access tokens."""
    now = datetime.now(timezone.utc)
    user.token_version = (user.token_version or 0) + 1
    db.query(RefreshToken).filter(
        RefreshToken.user_id == user.id,
        RefreshToken.revoked_at.is_(None),
    ).update({"revoked_at": now})


def _verify_csrf(request: Request) -> None:
    csrf_cookie = request.cookies.get(CSRF_COOKIE_NAME)
    csrf_header = request.headers.get("x-csrf-token")
    if not csrf_cookie or not csrf_header or csrf_cookie != csrf_header:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Invalid or missing CSRF token",
        )


@router.post("/login", response_model=LoginResponse)
def login(
    body: LoginRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
):
    login_limiter(request, account_id=body.login_id)

    user = db.query(User).filter(User.email == body.login_id).first()
    if not user or not verify_password(body.password, user.password_hash):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials")

    if not user.is_active:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Inactive user")

    access_token = create_access_token(
        subject=user.id,
        role=user.role.value,
        department_id=user.department_id,
        token_version=user.token_version or 0,
    )
    raw_refresh, _ = _issue_refresh_token(db, user.id)
    csrf_token = generate_csrf_token()
    db.commit()

    _set_auth_cookies(response, raw_refresh, csrf_token)

    return LoginResponse(
        access_token=access_token,
        role=user.role.value,
        requires_password_change=user.must_change_password,
        user_id=user.id,
        csrf_token=csrf_token,
    )


@router.post("/refresh", response_model=RefreshResponse)
def refresh_token(request: Request, response: Response, db: Session = Depends(get_db)):
    refresh_limiter(request)
    raw_cookie = request.cookies.get(REFRESH_COOKIE_NAME)
    if not raw_cookie:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Missing refresh token")

    _verify_csrf(request)

    token_hash = hash_token(raw_cookie)
    record = db.query(RefreshToken).filter(RefreshToken.token_hash == token_hash).first()
    now = datetime.now(timezone.utc)

    if not record:
        _clear_auth_cookies(response)
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid refresh token")

    # Reuse detection: if an already-revoked token is replayed, revoke entire family.
    if record.revoked_at is not None:
        db.query(RefreshToken).filter(
            RefreshToken.family_id == record.family_id,
            RefreshToken.revoked_at.is_(None),
        ).update({"revoked_at": now})
        db.commit()
        _clear_auth_cookies(response)
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Refresh token revoked")

    expires_at = record.expires_at
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)
    if expires_at <= now:
        record.revoked_at = now
        db.commit()
        _clear_auth_cookies(response)
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Refresh token expired")

    user = db.query(User).filter(User.id == record.user_id).first()
    if not user or not user.is_active:
        record.revoked_at = now
        db.commit()
        _clear_auth_cookies(response)
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Account is inactive")

    # Rotate refresh token
    new_raw, new_rec = _issue_refresh_token(db, user.id, family_id=record.family_id)
    record.revoked_at = now
    record.replaced_by_hash = new_rec.token_hash

    access_token = create_access_token(
        subject=user.id,
        role=user.role.value,
        department_id=user.department_id,
        token_version=user.token_version or 0,
    )
    csrf_token = generate_csrf_token()
    db.commit()

    _set_auth_cookies(response, new_raw, csrf_token)
    return RefreshResponse(access_token=access_token, csrf_token=csrf_token)


@router.post("/first-time-signup")
def first_time_signup(body: FirstTimeSignupRequest, request: Request, db: Session = Depends(get_db)):
    login_limiter(request, account_id=body.login_id)

    user = db.query(User).filter(User.email == body.login_id).first()
    if not user or not verify_password(body.initial_password, user.password_hash):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid initial credentials")

    if not user.is_active:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Inactive user")

    if not user.must_change_password:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Account already registered. Please log in.")

    ok, msg = validate_password_policy(body.new_password)
    if not ok:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=msg)

    user.password_hash = get_password_hash(body.new_password)
    user.must_change_password = False
    revoke_all_user_sessions(db, user)
    db.commit()
    return {"message": "Account registered successfully."}


@router.post("/change-password")
def change_password(
    body: ChangePasswordRequest,
    response: Response,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if not verify_password(body.current_password, current_user.password_hash):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Incorrect current password")

    ok, msg = validate_password_policy(body.new_password)
    if not ok:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=msg)

    current_user.password_hash = get_password_hash(body.new_password)
    current_user.must_change_password = False
    revoke_all_user_sessions(db, current_user)
    db.commit()

    # Re-issue fresh session cookies so the user stays signed in cleanly
    access_token = create_access_token(
        subject=current_user.id,
        role=current_user.role.value,
        department_id=current_user.department_id,
        token_version=current_user.token_version,
    )
    raw_refresh, _ = _issue_refresh_token(db, current_user.id)
    csrf_token = generate_csrf_token()
    db.commit()
    _set_auth_cookies(response, raw_refresh, csrf_token)

    return {
        "message": "Password updated successfully",
        "access_token": access_token,
        "csrf_token": csrf_token,
    }


@router.post("/forgot-password")
def forgot_password(body: ForgotPasswordRequest, request: Request, db: Session = Depends(get_db)):
    forgot_password_limiter(request, account_id=body.login_id)

    user = db.query(User).filter(User.email == body.login_id).first()
    if user and user.is_active:
        token, token_hash = generate_reset_token()
        expires_at = datetime.now(timezone.utc) + timedelta(minutes=settings.RESET_TOKEN_EXPIRATION_MINUTES)
        db.add(PasswordResetToken(user_id=user.id, token_hash=token_hash, expires_at=expires_at))
        db.commit()

        if "@" in user.email:
            reset_link = f"{settings.FRONTEND_URL.rstrip('/')}/reset-password?token={token}"
            send_password_reset_email(user.email, reset_link)

    # Identical response prevents account enumeration
    return {"message": "If the account exists, password reset instructions have been initiated."}


@router.post("/reset-password")
def reset_password(body: ResetPasswordRequest, request: Request, db: Session = Depends(get_db)):
    reset_password_limiter(request)
    token_hash = hash_reset_token(body.token)
    now = datetime.now(timezone.utc)

    reset_record = (
        db.query(PasswordResetToken)
        .filter(
            PasswordResetToken.token_hash == token_hash,
            PasswordResetToken.used_at.is_(None),
            PasswordResetToken.expires_at > now,
        )
        .first()
    )

    if not reset_record:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid or expired reset token")

    ok, msg = validate_password_policy(body.new_password)
    if not ok:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=msg)

    user = reset_record.user
    if not user or not user.is_active:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid user")

    user.password_hash = get_password_hash(body.new_password)
    user.must_change_password = False
    reset_record.used_at = now
    revoke_all_user_sessions(db, user)
    db.commit()

    return {"message": "Password reset successfully"}


@router.get("/me", response_model=UserMeResponse)
def get_me(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    user = (
        db.query(User)
        .options(
            joinedload(User.department),
            joinedload(User.student_profile),
            joinedload(User.teacher_profile),
        )
        .filter(User.id == current_user.id)
        .first()
    )
    display_name = user.full_name
    if not display_name and user.student_profile:
        display_name = user.student_profile.name
    if not display_name and user.teacher_profile:
        display_name = user.teacher_profile.name

    return UserMeResponse(
        id=user.id,
        email=user.email,
        full_name=display_name,
        role=user.role.value,
        department_id=user.department_id,
        department_name=user.department.name if user.department else None,
        is_active=user.is_active,
        must_change_password=user.must_change_password,
    )


@router.post("/logout")
def logout(request: Request, response: Response, db: Session = Depends(get_db)):
    raw_cookie = request.cookies.get(REFRESH_COOKIE_NAME)
    if raw_cookie:
        token_hash = hash_token(raw_cookie)
        record = db.query(RefreshToken).filter(RefreshToken.token_hash == token_hash).first()
        if record:
            user = db.query(User).filter(User.id == record.user_id).first()
            if user:
                revoke_all_user_sessions(db, user)
            else:
                record.revoked_at = datetime.now(timezone.utc)
            db.commit()

    _clear_auth_cookies(response)
    return {"message": "Logged out successfully"}
