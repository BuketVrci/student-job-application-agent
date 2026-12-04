from app.models.job import Job
from app.models.profile import StudentProfile, TargetRoleType

ROLE_TYPE_WEIGHT = 30
REMOTE_WEIGHT = 20
LOCATION_WEIGHT = 20
SKILLS_WEIGHT = 30
MAX_SCORE = ROLE_TYPE_WEIGHT + REMOTE_WEIGHT + LOCATION_WEIGHT + SKILLS_WEIGHT


def compute_rule_based_score(profile: StudentProfile, job: Job) -> tuple[float, list[str]]:
    reasons: list[str] = []
    score = 0.0
    title_lower = job.title.lower()
    # The column is a plain String, so a profile loaded from the DB has target_role_type
    # as a raw str, not a TargetRoleType instance — normalize before using .value.
    target_role_type = TargetRoleType(profile.target_role_type)

    if target_role_type == TargetRoleType.EITHER:
        if any(keyword in title_lower for keyword in ("werkstudent", "praktikum", "intern")):
            score += ROLE_TYPE_WEIGHT
            reasons.append("matches your target role type")
    elif target_role_type.value in title_lower:
        score += ROLE_TYPE_WEIGHT
        reasons.append(f"title matches your target role ({target_role_type.value})")

    if job.remote and profile.remote_ok:
        score += REMOTE_WEIGHT
        reasons.append("offers remote work, which you're open to")
    elif not job.remote:
        score += REMOTE_WEIGHT

    if profile.preferred_cities:
        if job.location and any(
            city.lower() in job.location.lower() for city in profile.preferred_cities
        ):
            score += LOCATION_WEIGHT
            reasons.append("located in one of your preferred cities")
    else:
        score += LOCATION_WEIGHT

    if profile.skills:
        haystack = f"{job.title} {job.description}".lower()
        matched_skills = [skill for skill in profile.skills if skill.lower() in haystack]
        if matched_skills:
            score += SKILLS_WEIGHT * (len(matched_skills) / len(profile.skills))
            reasons.append(f"mentions skills you have: {', '.join(matched_skills)}")
    else:
        score += SKILLS_WEIGHT / 2

    percentage = round((score / MAX_SCORE) * 100, 1)
    return percentage, reasons
