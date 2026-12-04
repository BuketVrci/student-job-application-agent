import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict

from app.models.document import DocumentLanguage, DocumentType

GeneratableDocumentType = Literal["tailored_cv", "cover_letter"]


class GenerateDocumentRequest(BaseModel):
    application_id: uuid.UUID


class GeneratedContent(BaseModel):
    content: str
    language: DocumentLanguage


class SaveDocumentRequest(BaseModel):
    application_id: uuid.UUID
    type: GeneratableDocumentType
    content: str
    language: DocumentLanguage


class DocumentRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    type: DocumentType
    language: DocumentLanguage
    original_filename: str
    content_text: str | None
    created_at: datetime
