import re
import uuid
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.api.routes.applications import get_owned_application
from app.db.session import get_db
from app.models.application import ApplicationStatus
from app.models.document import Document, DocumentType
from app.models.profile import StudentProfile
from app.models.user import User
from app.schemas.document import (
    DocumentRead,
    GeneratedContent,
    GenerateDocumentRequest,
    SaveDocumentRequest,
)
from app.services.documents.cover_letter_generator import generate_cover_letter
from app.services.documents.cv_generator import generate_tailored_cv
from app.services.documents.email_draft_generator import generate_email_draft
from app.services.documents.export import render_docx, render_pdf
from app.services.llm.errors import LLMGenerationError

router = APIRouter()

STORAGE_ROOT = "storage/generated"

DOCUMENT_TYPE_MAP = {
    "tailored_cv": DocumentType.TAILORED_CV,
    "cover_letter": DocumentType.COVER_LETTER,
}


def _slugify(text: str, max_length: int = 80) -> str:
    # Job/company names can contain arbitrary unicode (umlauts, symbols, emoji),
    # but HTTP header values must be Latin-1-safe — keep filenames plain ASCII.
    ascii_text = text.encode("ascii", "ignore").decode("ascii")
    slug = re.sub(r"[^A-Za-z0-9]+", "_", ascii_text).strip("_")
    return (slug or "document")[:max_length]


async def _get_profile(db: AsyncSession, user: User) -> StudentProfile:
    result = await db.execute(select(StudentProfile).where(StudentProfile.user_id == user.id))
    profile = result.scalar_one_or_none()
    if profile is None:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Complete your profile first")
    return profile


async def _get_profile_and_base_cv_text(db: AsyncSession, user: User) -> tuple[StudentProfile, str]:
    result = await db.execute(select(StudentProfile).where(StudentProfile.user_id == user.id))
    profile = result.scalar_one_or_none()
    if profile is None:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Complete your profile first")
    if profile.base_cv_document_id is None:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST, "Upload a base CV before generating tailored documents"
        )
    base_cv = await db.get(Document, profile.base_cv_document_id)
    return profile, (base_cv.content_text if base_cv else None) or ""


@router.post("/generate/cv", response_model=GeneratedContent)
async def generate_cv(
    payload: GenerateDocumentRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> GeneratedContent:
    application = await get_owned_application(db, current_user, payload.application_id)
    profile, base_cv_text = await _get_profile_and_base_cv_text(db, current_user)

    try:
        content, language = await generate_tailored_cv(profile, application.job, base_cv_text)
    except LLMGenerationError as exc:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, str(exc)) from exc

    return GeneratedContent(content=content, language=language)


@router.post("/generate/cover-letter", response_model=GeneratedContent)
async def generate_cover_letter_route(
    payload: GenerateDocumentRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> GeneratedContent:
    application = await get_owned_application(db, current_user, payload.application_id)
    profile, base_cv_text = await _get_profile_and_base_cv_text(db, current_user)

    try:
        content, language = await generate_cover_letter(profile, application.job, base_cv_text)
    except LLMGenerationError as exc:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, str(exc)) from exc

    return GeneratedContent(content=content, language=language)


@router.post("/generate/email", response_model=GeneratedContent)
async def generate_email_draft_route(
    payload: GenerateDocumentRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> GeneratedContent:
    application = await get_owned_application(db, current_user, payload.application_id)
    profile = await _get_profile(db, current_user)

    try:
        content, language = await generate_email_draft(
            profile, application.job, current_user.full_name
        )
    except LLMGenerationError as exc:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, str(exc)) from exc

    return GeneratedContent(content=content, language=language)


@router.post("/save", response_model=DocumentRead, status_code=status.HTTP_201_CREATED)
async def save_document(
    payload: SaveDocumentRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> Document:
    application = await get_owned_application(db, current_user, payload.application_id)
    document_type = DOCUMENT_TYPE_MAP[payload.type]
    title = _slugify(f"{document_type.value}_{application.job.company}_{application.job.title}")

    pdf_bytes = render_pdf(
        payload.content, title=f"{application.job.title} — {application.job.company}"
    )
    dir_path = Path(STORAGE_ROOT) / str(current_user.id)
    dir_path.mkdir(parents=True, exist_ok=True)
    document_id = uuid.uuid4()
    file_path = dir_path / f"{document_id}.pdf"
    file_path.write_bytes(pdf_bytes)

    document = Document(
        id=document_id,
        user_id=current_user.id,
        type=document_type,
        language=payload.language,
        file_path=str(file_path),
        original_filename=f"{title}.pdf",
        content_text=payload.content,
    )
    db.add(document)
    await db.flush()

    if document_type == DocumentType.TAILORED_CV:
        application.cv_document_id = document.id
    else:
        application.cover_letter_document_id = document.id
    if application.status == ApplicationStatus.FOUND:
        application.status = ApplicationStatus.DRAFT_READY

    await db.commit()
    await db.refresh(document)
    return document


@router.get("/{document_id}/download")
async def download_document(
    document_id: uuid.UUID,
    format: str = Query("pdf", pattern="^(pdf|docx)$"),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> Response:
    document = await db.get(Document, document_id)
    if document is None or document.user_id != current_user.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Document not found")

    stem = document.original_filename.rsplit(".", 1)[0]
    if format == "pdf":
        with open(document.file_path, "rb") as fh:
            content = fh.read()
        media_type = "application/pdf"
        filename = f"{stem}.pdf"
    else:
        content = render_docx(document.content_text or "")
        media_type = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
        filename = f"{stem}.docx"

    return Response(
        content=content,
        media_type=media_type,
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
