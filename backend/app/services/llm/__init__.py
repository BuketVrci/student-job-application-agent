from app.core.config import get_settings
from app.services.llm.anthropic_provider import AnthropicProvider
from app.services.llm.base import LLMProvider
from app.services.llm.gemini_provider import GeminiProvider
from app.services.llm.ollama_provider import OllamaProvider
from app.services.llm.openai_provider import OpenAIProvider

__all__ = ["LLMProvider", "get_llm_provider"]


def get_llm_provider() -> LLMProvider:
    settings = get_settings()
    provider = settings.llm_provider.lower()
    if provider == "openai":
        return OpenAIProvider(settings.openai_api_key)
    if provider == "anthropic":
        return AnthropicProvider(settings.anthropic_api_key)
    if provider == "gemini":
        return GeminiProvider(settings.gemini_api_key)
    return OllamaProvider(settings.ollama_base_url, settings.ollama_model)
