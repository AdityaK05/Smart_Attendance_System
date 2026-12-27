from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, ConfigDict, Field


class FaceRegistrationResponse(BaseModel):
    success: bool
    face_registered: bool
    message: str
    good_frames_used: int = 0
    liveness_note: Optional[str] = None


class FaceStatusResponse(BaseModel):
    face_registered: bool
    consent_version: Optional[str] = None
    required_consent_version: str = "1.0"
    consented_at: Optional[datetime] = None
    face_opted_out: bool = False
    pending_reregistration_request: bool = False
    reregistration_approved: bool = False


class ConsentRequest(BaseModel):
    accepted: bool
    consent_version: str = Field(..., min_length=1, max_length=20)


class ReRegistrationRequestCreate(BaseModel):
    reason: Optional[str] = Field(None, max_length=500)


class ReRegistrationDecision(BaseModel):
    comment: Optional[str] = Field(None, max_length=500)


class ReRegistrationRequestResponse(BaseModel):
    id: int
    student_id: int
    student_name: Optional[str] = None
    student_usn: Optional[str] = None
    reason: Optional[str] = None
    status: str
    review_comment: Optional[str] = None
    created_at: datetime
    reviewed_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)


class RecognizedFace(BaseModel):
    bbox: List[float]
    student_id: Optional[int] = None
    usn: Optional[str] = None
    name: Optional[str] = None
    match_score: Optional[float] = None
    recognized: bool
    needs_review: bool = False
    reason: str


class RecognitionTestResponse(BaseModel):
    faces: List[RecognizedFace]
