from typing import Optional

from pydantic import BaseModel, Field, field_validator


class LoginRequest(BaseModel):
    login_id: str = Field(..., min_length=1, max_length=100)
    password: str = Field(..., min_length=1, max_length=128)

    @field_validator("login_id")
    @classmethod
    def strip_login_id(cls, v: str) -> str:
        s = v.strip()
        if not s:
            raise ValueError("Login ID cannot be blank")
        return s


class LoginResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    role: str
    requires_password_change: bool
    user_id: int
    csrf_token: Optional[str] = None


class RefreshResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    csrf_token: Optional[str] = None


class ChangePasswordRequest(BaseModel):
    current_password: str = Field(..., min_length=1, max_length=128)
    new_password: str = Field(..., min_length=10, max_length=128)


class ForgotPasswordRequest(BaseModel):
    login_id: str = Field(..., min_length=1, max_length=100)

    @field_validator("login_id")
    @classmethod
    def strip_login_id(cls, v: str) -> str:
        return v.strip()


class FirstTimeSignupRequest(BaseModel):
    login_id: str = Field(..., min_length=1, max_length=100)
    initial_password: str = Field(..., min_length=1, max_length=128)
    new_password: str = Field(..., min_length=10, max_length=128)

    @field_validator("login_id")
    @classmethod
    def strip_login_id(cls, v: str) -> str:
        return v.strip()


class ResetPasswordRequest(BaseModel):
    token: str = Field(..., min_length=16, max_length=256)
    new_password: str = Field(..., min_length=10, max_length=128)


class UserMeResponse(BaseModel):
    id: int
    email: str
    full_name: Optional[str] = None
    role: str
    department_id: Optional[int] = None
    department_name: Optional[str] = None
    is_active: bool
    must_change_password: bool
