from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator


class TeacherCreate(BaseModel):
    employee_id: str = Field(..., min_length=2, max_length=50)
    name: str = Field(..., min_length=2, max_length=150)

    @field_validator("employee_id", "name")
    @classmethod
    def strip_fields(cls, v: str) -> str:
        s = v.strip()
        if not s:
            raise ValueError("Field cannot be blank")
        return s


class TeacherUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=2, max_length=150)
    employee_id: Optional[str] = Field(None, min_length=2, max_length=50)
    is_active: Optional[bool] = None

    @field_validator("employee_id", "name")
    @classmethod
    def strip_fields(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        s = v.strip()
        if not s:
            raise ValueError("Field cannot be blank")
        return s


class TeacherProfileResponse(BaseModel):
    id: Optional[int] = None
    employee_id: str
    name: str

    model_config = ConfigDict(from_attributes=True)


class TeacherResponse(BaseModel):
    id: int
    is_active: bool
    department_id: int
    profile: Optional[TeacherProfileResponse] = None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class TeacherCreationResponse(BaseModel):
    teacher: TeacherResponse
    temporary_password: str


class TeacherAssignmentCreate(BaseModel):
    teacher_id: int = Field(..., ge=1)
    subject_id: Optional[int] = Field(None, ge=1)
    semester: int = Field(..., ge=1, le=10)
    section: str = Field(..., min_length=1, max_length=10)

    @field_validator("section")
    @classmethod
    def strip_section(cls, v: str) -> str:
        return v.strip().upper()


class TeacherAssignmentResponse(BaseModel):
    id: int
    teacher_id: int
    teacher_name: Optional[str] = None
    department_id: int
    subject_id: Optional[int] = None
    subject_name: Optional[str] = None
    subject_code: Optional[str] = None
    semester: int
    section: str
    is_active: bool

    model_config = ConfigDict(from_attributes=True)
