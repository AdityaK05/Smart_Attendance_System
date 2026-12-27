from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator


class HODCreate(BaseModel):
    email: EmailStr
    name: str = Field(..., min_length=2, max_length=150)
    department_id: int = Field(..., ge=1)

    @field_validator("name")
    @classmethod
    def strip_name(cls, v: str) -> str:
        s = v.strip()
        if not s:
            raise ValueError("Name cannot be blank")
        return s


class HODUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=2, max_length=150)
    email: Optional[EmailStr] = None
    department_id: Optional[int] = Field(None, ge=1)
    is_active: Optional[bool] = None

    @field_validator("name")
    @classmethod
    def strip_name(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        s = v.strip()
        if not s:
            raise ValueError("Name cannot be blank")
        return s


class HODResponse(BaseModel):
    id: int
    email: str
    is_active: bool
    department_id: int
    department_name: Optional[str] = None
    name: str | None = None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class HODCreationResponse(BaseModel):
    hod: HODResponse
    temporary_password: str
