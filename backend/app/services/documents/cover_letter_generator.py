from app.models.document import DocumentLanguage
from app.models.job import Job
from app.models.profile import StudentProfile, TargetRoleType
from app.services.documents.language import target_language
from app.services.llm import get_llm_provider
from app.services.llm.errors import LLMGenerationError

SYSTEM_PROMPT = (
    "You are an expert career writer helping a student write a cover letter for a specific "
    "job application in Germany. Write a concise, specific, genuine-sounding cover letter "
    "(3-4 short paragraphs) that connects the student's real background to this particular "
    "role. Never invent experience, employers, or qualifications beyond what is given. "
    "Return only the cover letter text, with no commentary before or after it."
)


async def generate_cover_letter(
    profile: StudentProfile, job: Job, base_cv_text: str
) -> tuple[str, DocumentLanguage]:
    language = target_language(profile)
    role_type = TargetRoleType(profile.target_role_type)
    prompt = (
        f"Student profile: field of study: {profile.field_of_study or 'unspecified'}; "
        f"target role: {role_type.value}; skills: {', '.join(profile.skills) or 'none listed'}.\n"
        f"Student's base CV:\n{base_cv_text[:3000]}\n\n"
        f"Target job: {job.title} at {job.company}, location: {job.location or 'unspecified'}.\n"
        f"Job description: {job.description[:1500]}\n\n"
        f"Write the cover letter in {'German' if language == DocumentLanguage.DE else 'English'}."
    )

    try:
        content = await get_llm_provider().complete(prompt, system=SYSTEM_PROMPT)
    except Exception as exc:
        raise LLMGenerationError(
            "Could not generate a cover letter right now. Make sure your configured LLM "
            "provider is reachable (e.g. an Ollama model is pulled) and try again."
        ) from exc

    if not content.strip():
        raise LLMGenerationError("The AI returned an empty response. Please try again.")

    return content.strip(), language
