from app.models.document import DocumentLanguage
from app.models.job import Job
from app.models.profile import StudentProfile
from app.services.documents.language import target_language
from app.services.llm import get_llm_provider
from app.services.llm.errors import LLMGenerationError

SYSTEM_PROMPT = (
    "You are an expert career writer helping a student tailor their CV for a specific job "
    "application in Germany. Rewrite and reorganize the student's existing CV content to "
    "highlight the experience and skills most relevant to the target job, in the requested "
    "language. Keep it truthful: only reorganize, rephrase, or emphasize what is already in "
    "the base CV — never invent new experience, employers, or qualifications. Return only "
    "the tailored CV text, with no commentary before or after it."
)


async def generate_tailored_cv(
    profile: StudentProfile, job: Job, base_cv_text: str
) -> tuple[str, DocumentLanguage]:
    language = target_language(profile)
    prompt = (
        f"Target job: {job.title} at {job.company}.\n"
        f"Job description: {job.description[:1500]}\n\n"
        f"Student's base CV:\n{base_cv_text[:4000]}\n\n"
        f"Write the tailored CV in "
        f"{'German' if language == DocumentLanguage.DE else 'English'}."
    )

    try:
        content = await get_llm_provider().complete(prompt, system=SYSTEM_PROMPT)
    except Exception as exc:
        raise LLMGenerationError(
            "Could not generate a tailored CV right now. Make sure your configured LLM "
            "provider is reachable (e.g. an Ollama model is pulled) and try again."
        ) from exc

    if not content.strip():
        raise LLMGenerationError("The AI returned an empty response. Please try again.")

    return content.strip(), language
