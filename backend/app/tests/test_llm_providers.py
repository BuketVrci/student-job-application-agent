import respx
from httpx import Response

from app.services.llm.anthropic_provider import AnthropicProvider
from app.services.llm.gemini_provider import GeminiProvider
from app.services.llm.ollama_provider import OllamaProvider
from app.services.llm.openai_provider import OpenAIProvider


async def test_ollama_provider_parses_response() -> None:
    provider = OllamaProvider(base_url="http://ollama:11434", model="llama3.1:8b")
    with respx.mock:
        respx.post("http://ollama:11434/api/generate").mock(
            return_value=Response(200, json={"response": " Good fit. "})
        )
        result = await provider.complete("prompt", system="system")
    assert result == "Good fit."


async def test_openai_provider_parses_response() -> None:
    provider = OpenAIProvider(api_key="test-key")
    with respx.mock:
        respx.post(OpenAIProvider.BASE_URL).mock(
            return_value=Response(
                200,
                json={"choices": [{"message": {"content": " Good fit. "}}]},
            )
        )
        result = await provider.complete("prompt", system="system")
    assert result == "Good fit."


async def test_anthropic_provider_parses_response() -> None:
    provider = AnthropicProvider(api_key="test-key")
    with respx.mock:
        respx.post(AnthropicProvider.BASE_URL).mock(
            return_value=Response(200, json={"content": [{"text": " Good fit. "}]})
        )
        result = await provider.complete("prompt", system="system")
    assert result == "Good fit."


async def test_gemini_provider_parses_response() -> None:
    provider = GeminiProvider(api_key="test-key")
    with respx.mock:
        respx.post(f"{GeminiProvider.BASE_URL}/gemini-1.5-flash:generateContent").mock(
            return_value=Response(
                200,
                json={"candidates": [{"content": {"parts": [{"text": " Good fit. "}]}}]},
            )
        )
        result = await provider.complete("prompt", system="system")
    assert result == "Good fit."
