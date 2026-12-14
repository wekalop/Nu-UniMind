"""LLM client: sends one prompt to Gemini and returns the text answer."""

from collections.abc import Iterator
from functools import lru_cache

from google import genai
from google.genai import types
from pydantic import BaseModel

from app.core.config import get_settings

DEFAULT_MODEL = "gemini-2.5-flash"


# One Gemini client per process, built from LLM_API_KEY.
@lru_cache(maxsize=1)
def _client() -> genai.Client:
    settings = get_settings()
    if settings.llm_provider != "gemini":
        raise ValueError("Set LLM_PROVIDER=gemini in the root .env")
    key = settings.llm_api_key.get_secret_value()
    if not key:
        raise ValueError("Fill LLM_API_KEY in the root .env")
    return genai.Client(api_key=key)


# Ask the LLM with fixed rules (system) and the question plus passages (prompt).
def generate(system: str, prompt: str) -> str:
    response = _client().models.generate_content(
        model=get_settings().llm_model or DEFAULT_MODEL,
        contents=prompt,
        config=types.GenerateContentConfig(system_instruction=system, temperature=0.2),
    )
    return (response.text or "").strip()


# Ask the LLM for JSON in the shape of `schema` and return it validated.
def generate_json[T: BaseModel](system: str, prompt: str, schema: type[T]) -> T:
    response = _client().models.generate_content(
        model=get_settings().llm_model or DEFAULT_MODEL,
        contents=prompt,
        config=types.GenerateContentConfig(
            system_instruction=system,
            temperature=0,
            response_mime_type="application/json",
            response_schema=schema,
        ),
    )
    return schema.model_validate_json(response.text or "")


# Stream the answer text chunk by chunk as the LLM writes it.
def stream(system: str, prompt: str) -> Iterator[str]:
    for chunk in _client().models.generate_content_stream(
        model=get_settings().llm_model or DEFAULT_MODEL,
        contents=prompt,
        config=types.GenerateContentConfig(system_instruction=system, temperature=0.2),
    ):
        if chunk.text:
            yield chunk.text
