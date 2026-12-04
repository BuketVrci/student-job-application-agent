import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict

from app.models.profile import LanguagePreference, TargetRoleType


class StudentProfileRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    field_of_study: str | None
    target_role_type: TargetRoleType
    preferred_cities: list[str]
    remote_ok: bool
    language_preference: LanguagePreference
    skills: list[str]
    base_cv_document_id: uuid.UUID | None
    updated_at: datetime


class StudentProfileUpdate(BaseModel):
    field_of_study: str | None = None
    target_role_type: TargetRoleType | None = None
    preferred_cities: list[str] | None = None
    remote_ok: bool | None = None
    language_preference: LanguagePreference | None = None
    skills: list[str] | None = None
