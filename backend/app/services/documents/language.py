from app.models.document import DocumentLanguage
from app.models.profile import LanguagePreference, StudentProfile


def target_language(profile: StudentProfile) -> DocumentLanguage:
    preference = LanguagePreference(profile.language_preference)
    return DocumentLanguage.DE if preference == LanguagePreference.DE else DocumentLanguage.EN
