from app.models.document import DocumentLanguage
from app.models.job import Job
from app.models.profile import StudentProfile
from app.services.documents.language import target_language
from app.services.llm import get_llm_provider
from app.services.llm.errors import LLMGenerationError

SYSTEM_PROMPT = (
    "You are helping a student write a short application email to accompany their CV and "
    "cover letter for a job application in Germany. Write a brief, polite email: a subject "
    "line as the very first line in the form 'Subject: ...', a blank line, then a short "
    "greeting, 2-3 sentences stating the role being applied for and that the CV and cover "
    "letter are attached, and a polite sign-off with the student's name. Never invent "
    "experience or qualifications. Return only the email text, with no commentary before or "
    "after it."
)


async def generate_email_draft(
    profile: StudentProfile, job: Job, student_name: str
) -> tuple[str, DocumentLanguage]:
    language = target_language(profile)
    prompt = (
        f"Student name: {student_name}.\n"
        f"Target job: {job.title} at {job.company}.\n"
        f"Write the email in {'German' if language == DocumentLanguage.DE else 'English'}."
    )

    try:
        content = await get_llm_provider().complete(prompt, system=SYSTEM_PROMPT)
    except Exception as exc:
        raise LLMGenerationError(
            "Could not generate an email draft right now. Make sure your configured LLM "
            "provider is reachable (e.g. an Ollama model is pulled) and try again."
        ) from exc

    if not content.strip():
        raise LLMGenerationError("The AI returned an empty response. Please try again.")

    return content.strip(), language
