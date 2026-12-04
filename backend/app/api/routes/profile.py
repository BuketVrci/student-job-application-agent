import uuid
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, UploadFile, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.db.session import get_db
from app.models.document import Document, DocumentLanguage, DocumentType
from app.models.profile import StudentProfile
from app.models.user import User
from app.schemas.profile import StudentProfileRead, StudentProfileUpdate
from app.services.documents.cv_parser import SUPPORTED_EXTENSIONS, extract_text

router = APIRouter()

MAX_CV_SIZE_BYTES = 5 * 1024 * 1024
STORAGE_ROOT = Path("storage/cvs")


async def _get_or_create_profile(db: AsyncSession, user: User) -> StudentProfile:
    result = await db.execute(select(StudentProfile).where(StudentProfile.user_id == user.id))
    profile = result.scalar_one_or_none()
    if profile is None:
        profile = StudentProfile(user_id=user.id)
        db.add(profile)
        await db.commit()
        await db.refresh(profile)
    return profile


@router.get("/me", response_model=StudentProfileRead)
async def get_my_profile(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> StudentProfile:
    return await _get_or_create_profile(db, current_user)


@router.put("/me", response_model=StudentProfileRead)
async def update_my_profile(
    payload: StudentProfileUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> StudentProfile:
    profile = await _get_or_create_profile(db, current_user)
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(profile, field, value)
    await db.commit()
    await db.refresh(profile)
    return profile


@router.post("/me/cv", response_model=StudentProfileRead, status_code=status.HTTP_201_CREATED)
async def upload_cv(
    file: UploadFile,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> StudentProfile:
    suffix = Path(file.filename or "").suffix.lower()
    if suffix not in SUPPORTED_EXTENSIONS:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Only .pdf and .docx files are supported")

    content = await file.read()
    if len(content) > MAX_CV_SIZE_BYTES:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "File too large (max 5MB)")

    try:
        content_text = extract_text(file.filename or "", content)
    except ValueError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from exc

    user_dir = STORAGE_ROOT / str(current_user.id)
    user_dir.mkdir(parents=True, exist_ok=True)
    file_path = user_dir / f"{uuid.uuid4()}{suffix}"
    file_path.write_bytes(content)

    document = Document(
        user_id=current_user.id,
        type=DocumentType.BASE_CV,
        language=DocumentLanguage.EN,
        file_path=str(file_path),
        original_filename=file.filename or file_path.name,
        content_text=content_text,
    )
    db.add(document)
    await db.flush()

    profile = await _get_or_create_profile(db, current_user)
    profile.base_cv_document_id = document.id
    await db.commit()
    await db.refresh(profile)
    return profile
