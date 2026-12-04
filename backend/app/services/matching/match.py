import logging

from app.models.job import Job
from app.models.profile import StudentProfile, TargetRoleType
from app.services.llm import get_llm_provider
from app.services.matching.scorer import compute_rule_based_score

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = (
    "You are a career assistant helping a student evaluate whether a job posting fits their "
    "profile. Reply with a concise, specific 1-3 sentence explanation in English. Do not repeat "
    "the job title verbatim; focus on why it does or doesn't fit."
)


async def compute_match(profile: StudentProfile, job: Job) -> tuple[float, str]:
    score, reasons = compute_rule_based_score(profile, job)
    fallback_reasoning = (
        "This job " + "; ".join(reasons) + "."
        if reasons
        else "Limited overlap was found between this job and your profile."
    )

    prompt = (
        f"Student profile: field of study: {profile.field_of_study or 'unspecified'}; "
        f"target role: {TargetRoleType(profile.target_role_type).value}; "
        f"skills: {', '.join(profile.skills) or 'none listed'}; "
        f"preferred cities: {', '.join(profile.preferred_cities) or 'no preference'}; "
        f"remote OK: {profile.remote_ok}.\n\n"
        f"Job: {job.title} at {job.company}, location: {job.location or 'unspecified'}, "
        f"remote: {job.remote}. Rule-based match score: {score}/100.\n"
        f"Description excerpt: {job.description[:800]}\n\n"
        "Explain why this job is or isn't a good match for this student."
    )

    try:
        reasoning = await get_llm_provider().complete(prompt, system=SYSTEM_PROMPT)
    except Exception:
        logger.warning("LLM reasoning failed, falling back to rule-based reasoning", exc_info=True)
        reasoning = fallback_reasoning

    return score, reasoning or fallback_reasoning
