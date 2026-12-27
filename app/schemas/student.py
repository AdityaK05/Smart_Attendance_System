from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator


class StudentCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=150)
    usn: str = Field(..., min_length=2, max_length=50)
    initial_password: Optional[str] = Field(None, max_length=128)
    generate_demo_password: bool = False
    current_semester: int = Field(default=1, ge=1, le=10)
    current_section: str = Field(..., min_length=1, max_length=10)

    @field_validator("name", "usn", "current_section")
    @classmethod
    def strip_fields(cls, v: str) -> str:
        s = v.strip()
        if not s:
            raise ValueError("Field cannot be blank")
        return s


class StudentUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=150)
    current_semester: Optional[int] = Field(None, ge=1, le=10)
    current_section: Optional[str] = Field(None, min_length=1, max_length=10)

    @field_validator("name", "current_section")
    @classmethod
    def strip_fields(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        s = v.strip()
        if not s:
            raise ValueError("Field cannot be blank")
        return s


class StudentTransferRequest(BaseModel):
    to_department_id: int = Field(..., ge=1)
    to_semester: int = Field(..., ge=1, le=10)
    to_section: str = Field(..., min_length=1, max_length=10)
    reason: Optional[str] = Field(None, max_length=500)

    @field_validator("to_section")
    @classmethod
    def strip_sec(cls, v: str) -> str:
        s = v.strip().upper()
        if not s:
            raise ValueError("Section cannot be blank")
        return s


class TransferDecisionRequest(BaseModel):
    comment: Optional[str] = Field(None, max_length=500)


class StudentTransferResponse(BaseModel):
    id: int
    student_id: int
    student_name: Optional[str] = None
    student_usn: Optional[str] = None
    from_department_id: int
    to_department_id: int
    from_semester: int
    to_semester: int
    from_section: str
    to_section: str
    status: str
    reason: Optional[str] = None
    decision_comment: Optional[str] = None
    transferred_at: datetime
    decided_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)


class StudentProfileResponse(BaseModel):
    id: Optional[int] = None
    usn: str
    name: str
    current_semester: int
    current_section: str
    status: str
    face_opted_out: bool = False
    biometric_consent_version: Optional[str] = None

    model_config = ConfigDict(from_attributes=True)


class StudentResponse(BaseModel):
    id: int
    is_active: bool
    department_id: int
    profile: Optional[StudentProfileResponse] = None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class StudentCreationResponse(BaseModel):
    student: StudentResponse
    temporary_password: Optional[str] = None
