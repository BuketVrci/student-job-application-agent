import uuid

from app.models.job import Job, JobSource
from app.models.profile import LanguagePreference, StudentProfile, TargetRoleType
from app.services.matching.scorer import compute_rule_based_score


def _profile(**overrides) -> StudentProfile:
    defaults = dict(
        id=uuid.uuid4(),
        user_id=uuid.uuid4(),
        field_of_study="Computer Science",
        target_role_type=TargetRoleType.WERKSTUDENT,
        preferred_cities=["Berlin"],
        remote_ok=True,
        language_preference=LanguagePreference.BOTH,
        skills=["Python", "SQL"],
    )
    defaults.update(overrides)
    return StudentProfile(**defaults)


def _job(**overrides) -> Job:
    defaults = dict(
        id=uuid.uuid4(),
        external_id="job-1",
        source=JobSource.ARBEITNOW,
        title="Werkstudent Backend Engineer (Python)",
        company="Acme GmbH",
        location="Berlin, Germany",
        remote=True,
        description="We need someone who knows Python and SQL.",
        url="https://example.com/job-1",
    )
    defaults.update(overrides)
    return Job(**defaults)


def test_strong_match_scores_highly_with_reasons() -> None:
    score, reasons = compute_rule_based_score(_profile(), _job())
    assert score == 100.0
    assert len(reasons) == 4


def test_role_type_mismatch_drops_score() -> None:
    score, reasons = compute_rule_based_score(
        _profile(target_role_type=TargetRoleType.PRAKTIKUM), _job()
    )
    assert score < 100.0
    assert not any("target role" in reason for reason in reasons)


def test_no_skills_listed_gives_partial_neutral_credit() -> None:
    score, _ = compute_rule_based_score(_profile(skills=[]), _job())
    strong_score, _ = compute_rule_based_score(_profile(), _job())
    assert 0 < score < strong_score


def test_no_preferred_cities_does_not_penalize_location() -> None:
    score, reasons = compute_rule_based_score(
        _profile(preferred_cities=[]), _job(location="Munich, Germany")
    )
    assert not any("preferred cities" in reason for reason in reasons)
    # Location weight is still credited (no preference set), only the explicit match reason drops.
    assert score == 100.0


def test_location_mismatch_when_cities_preferred() -> None:
    score, reasons = compute_rule_based_score(_profile(), _job(location="Munich, Germany"))
    assert not any("preferred cities" in reason for reason in reasons)
    assert score < 100.0
